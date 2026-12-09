"""
Shared navigation state updated by the NMEA receiver and read by the HDF5 logger.
"""
import threading
import time
import math

AIS_TIMEOUT_S = 600   # forget AIS targets not heard from in 10 minutes


class AISTarget:
    __slots__ = ['mmsi', 'cls', 'nav_status', 'sog', 'cog', 'hdg',
                 'lat', 'lon', 'rot', 'ship_type', 'imo',
                 'callsign', 'ship_name', 'last_seen']

    def __init__(self):
        self.mmsi = 0
        self.cls = 0          # 0 = Class A, 1 = Class B
        self.nav_status = 0
        self.sog = float('nan')
        self.cog = float('nan')
        self.hdg = float('nan')
        self.lat = float('nan')
        self.lon = float('nan')
        self.rot = 0
        self.ship_type = 0
        self.imo = 0
        self.callsign = ''
        self.ship_name = ''
        self.last_seen = time.monotonic()


class NavigationState:
    """Thread-safe container for platform navigation data and AIS targets."""

    def __init__(self):
        self._lock = threading.Lock()
        self.lat = float('nan')
        self.lon = float('nan')
        self.heading = float('nan')
        self.cog = float('nan')
        self.sog = float('nan')          # knots
        self.ais_targets: dict[int, AISTarget] = {}  # keyed by MMSI

    def update_position(self, lat, lon):
        with self._lock:
            self.lat = lat
            self.lon = lon

    def update_heading(self, heading):
        with self._lock:
            self.heading = heading

    def update_cog_sog(self, cog, sog):
        with self._lock:
            self.cog = cog
            self.sog = sog

    def update_ais(self, target: AISTarget):
        target.last_seen = time.monotonic()
        with self._lock:
            self.ais_targets[target.mmsi] = target

    def snapshot(self):
        """Return a consistent snapshot of current state, expiring stale AIS targets."""
        now = time.monotonic()
        with self._lock:
            self.ais_targets = {
                mmsi: t for mmsi, t in self.ais_targets.items()
                if now - t.last_seen < AIS_TIMEOUT_S
            }
            return {
                'lat': self.lat,
                'lon': self.lon,
                'heading': self.heading,
                'cog': self.cog,
                'sog': self.sog,
                'ais_targets': list(self.ais_targets.values()),
            }
