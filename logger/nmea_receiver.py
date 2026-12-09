"""
Reads NMEA 0183 sentences from a USB serial port.
Parses: GGA, RMC, VTG for position/COG/SOG/heading, and AIS AIVDM/AIVDO.
"""
import threading
import logging
import math
import time
import serial
import pynmea2
from nav_state import NavigationState, AISTarget

try:
    import pyais
    HAS_PYAIS = True
except ImportError:
    HAS_PYAIS = False
    logging.warning("pyais not available — AIS targets will not be decoded")

log = logging.getLogger(__name__)


class NMEAReceiver(threading.Thread):
    def __init__(self, port: str, baud: int, nav_state: NavigationState):
        super().__init__(daemon=True, name='NMEAReceiver')
        self._port = port
        self._baud = baud
        self._nav = nav_state
        self._stop_event = threading.Event()
        self._ais_buffer: dict[str, list] = {}  # multi-sentence AIS buffer

    def stop(self):
        self._stop_event.set()

    def run(self):
        while not self._stop_event.is_set():
            try:
                self._connect_and_read()
            except Exception as e:
                if not self._stop_event.is_set():
                    log.error("NMEA serial error: %s — retrying in 3s", e)
                    self._stop_event.wait(3)

    def _connect_and_read(self):
        log.info("Opening serial port %s at %d baud", self._port, self._baud)
        with serial.Serial(self._port, self._baud, timeout=1) as ser:
            log.info("Serial port open")
            last_status = 0.0
            while not self._stop_event.is_set():
                line = ser.readline()
                if not line:
                    continue
                try:
                    sentence = line.decode('ascii', errors='ignore').strip()
                    self._parse(sentence)
                except Exception as e:
                    log.debug("Parse error: %s — %r", e, line)

                now = time.monotonic()
                if now - last_status >= 10.0:
                    self._log_status()
                    last_status = now

    def _log_status(self):
        snap = self._nav.snapshot()
        def _f(v): return f'{v:.4f}' if not math.isnan(v) else 'n/a'

        log.info("--- NMEA status ---")
        log.info("  Position : lat=%-12s lon=%s",
                 _f(snap['lat']), _f(snap['lon']))
        log.info("  Heading  : %s °   COG: %s °   SOG: %s kn",
                 _f(snap['heading']), _f(snap['cog']), _f(snap['sog']))

        targets = snap['ais_targets']
        log.info("  AIS targets: %d", len(targets))
        for t in sorted(targets, key=lambda x: x.mmsi):
            log.info("    MMSI %-10d  %-21s  %-8s  "
                     "lat=%7.3f lon=%8.3f  sog=%5.1f kn  cog=%5.1f°  hdg=%5.1f°",
                     t.mmsi,
                     t.ship_name.strip() or '(no name)',
                     t.callsign.strip(),
                     float(t.lat)  if not math.isnan(float(t.lat))  else 0,
                     float(t.lon)  if not math.isnan(float(t.lon))  else 0,
                     float(t.sog) if not math.isnan(float(t.sog)) else 0,
                     float(t.cog) if not math.isnan(float(t.cog)) else 0,
                     float(t.hdg) if not math.isnan(float(t.hdg)) else 0,
                     )
        log.info("-------------------")

    def _parse(self, sentence: str):
        if not sentence.startswith('$') and not sentence.startswith('!'):
            return

        # AIS sentences
        if 'VDM' in sentence or 'VDO' in sentence:
            self._handle_ais(sentence)
            return

        try:
            msg = pynmea2.parse(sentence)
        except pynmea2.ParseError:
            return

        if isinstance(msg, pynmea2.GGA):
            if msg.latitude and msg.longitude:
                self._nav.update_position(msg.latitude, msg.longitude)
                log.debug("GGA  lat=%.5f lon=%.5f", msg.latitude, msg.longitude)

        elif isinstance(msg, pynmea2.RMC):
            if msg.latitude and msg.longitude:
                self._nav.update_position(msg.latitude, msg.longitude)
            if msg.spd_over_grnd is not None and msg.true_course is not None:
                self._nav.update_cog_sog(float(msg.true_course), float(msg.spd_over_grnd))
                log.debug("RMC  lat=%.5f lon=%.5f  cog=%.1f  sog=%.1f",
                          msg.latitude, msg.longitude,
                          float(msg.true_course), float(msg.spd_over_grnd))

        elif isinstance(msg, pynmea2.VTG):
            cog = float(msg.true_track) if msg.true_track is not None else float('nan')
            sog = float(msg.spd_over_grnd_kts) if msg.spd_over_grnd_kts is not None else float('nan')
            if not math.isnan(cog) and not math.isnan(sog):
                self._nav.update_cog_sog(cog, sog)
                log.debug("VTG  cog=%.1f  sog=%.1f", cog, sog)

        elif isinstance(msg, pynmea2.HDT):
            if msg.heading is not None:
                self._nav.update_heading(float(msg.heading))
                log.debug("HDT  heading=%.1f", float(msg.heading))

        elif isinstance(msg, pynmea2.HDG):
            if msg.heading is not None:
                self._nav.update_heading(float(msg.heading))
                log.debug("HDG  heading=%.1f", float(msg.heading))

    def _handle_ais(self, sentence: str):
        if not HAS_PYAIS:
            return
        try:
            msg = pyais.decode(sentence)
            target = self._ais_to_target(msg)
            if target:
                self._nav.update_ais(target)
                log.debug("AIS  MMSI=%-10d  %-21s  sog=%.1f  cog=%.1f",
                          target.mmsi,
                          target.ship_name.strip() or '(no name)',
                          float(target.sog) if not math.isnan(float(target.sog)) else 0,
                          float(target.cog) if not math.isnan(float(target.cog)) else 0)
        except Exception as e:
            log.debug("AIS decode error: %s", e)

    @staticmethod
    def _ais_to_target(msg) -> AISTarget | None:
        if not hasattr(msg, 'mmsi') or not msg.mmsi:
            return None
        # Static & voyage data (Type 5 Class A, Type 24 Class B) carries no
        # position/dynamic fields — just name/callsign/IMO. Not useful for
        # this dataset, so drop them rather than overwrite a target's cached
        # position data with an all-NaN record.
        if getattr(msg, 'msg_type', None) in (5, 24):
            return None
        t = AISTarget()
        t.mmsi = int(msg.mmsi)

        def _f(attr, default=float('nan')):
            v = getattr(msg, attr, default)
            return float(v) if v is not None else default

        def _i(attr, default=0):
            v = getattr(msg, attr, default)
            return int(v) if v is not None else default

        t.cls = 1 if _i('msg_type') in (18, 19, 24) else 0
        t.nav_status = _i('status')
        t.sog = _f('speed')
        t.cog = _f('course')
        t.hdg = _f('heading')
        t.lat = _f('lat')
        t.lon = _f('lon')
        t.rot = _i('turn')
        t.ship_type = _i('ship_type')
        t.imo = _i('imo')
        t.callsign = str(getattr(msg, 'callsign', '') or '')[:8]
        t.ship_name = str(getattr(msg, 'shipname', '') or '')[:21]
        return t
