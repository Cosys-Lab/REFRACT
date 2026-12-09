"""
HDF5 logger: writes one radar rotation per group /frame_NNNNN.
One file per FRAMES_PER_FILE rotations, named radar_log_YYYYMMDD_HHMMSS.h5 (UTC).
The schema is documented in docs/data_format.md.
"""
import os
import math
import logging
import threading
from datetime import datetime, timezone

import h5py
import numpy as np

log = logging.getLogger(__name__)

SPOKES = 2048
SPOKE_LEN = 1024


class HDF5Logger:
    def __init__(self, output_dir: str, frames_per_file: int = 50,
                 frame_callback=None):
        self._dir = output_dir
        self._frames_per_file = frames_per_file
        self._frame_callback = frame_callback   # called with a dict after each frame
        self._lock = threading.Lock()
        self._current_file: str = ''
        self._frame_count: int = 0
        self._stats = {
            'frames_written': 0,
            'write_errors':   0,
            'files_created':  0,
        }
        os.makedirs(output_dir, exist_ok=True)

    @property
    def stats(self) -> dict:
        return dict(self._stats)

    def log_frame(self, polar_grid: np.ndarray, polar_grid_raw: np.ndarray,
                  bearing_deg: np.ndarray, range_m: float,
                  timestamp_ms: int, nav_snap: dict,
                  radar_ip: str, serial_no: str,
                  rotation_period_ms: int,
                  radar_name: str = 'Navico Halo A',
                  radar_id: int = 0):
        """
        Write one complete radar rotation to HDF5.
        polar_grid / polar_grid_raw : uint8 [SPOKES, SPOKE_LEN]
        bearing_deg                  : float32 [SPOKES]
        range_m                      : range in metres (scalar, same for all spokes in frame)
        """
        with self._lock:
            if not self._current_file or self._frame_count >= self._frames_per_file:
                self._open_new_file(timestamp_ms)

            path = self._current_file
            frame = self._frame_count

        # Always increment frame count so we never retry the same frame index
        with self._lock:
            self._frame_count += 1

        try:
            with h5py.File(path, 'a') as f:
                grp = f.create_group(f'/frame_{frame:05d}')
                self._write_radar_data(grp, polar_grid, polar_grid_raw,
                                       bearing_deg, range_m, timestamp_ms)
                self._write_platform(grp, nav_snap)
                self._write_radar_config(grp, range_m, radar_ip, serial_no,
                                         rotation_period_ms, radar_name, radar_id)
                self._write_ais(grp, nav_snap['ais_targets'],
                                nav_snap['lat'], nav_snap['lon'])
            self._stats['frames_written'] += 1
            log.info("Frame %d/%d → %s", frame + 1,
                     self._frames_per_file, os.path.basename(path))
            if self._frame_callback:
                self._frame_callback({
                    'polar_grid':  polar_grid,
                    'bearing_deg': bearing_deg,
                    'range_m':     range_m,
                    'timestamp':   datetime.fromtimestamp(
                                       timestamp_ms / 1000, tz=timezone.utc
                                   ).strftime('%Y-%m-%d %H:%M:%S'),
                    'lat':         nav_snap.get('lat', float('nan')),
                    'lon':         nav_snap.get('lon', float('nan')),
                    'heading':     nav_snap.get('heading', float('nan')),
                    'cog':         nav_snap.get('cog', float('nan')),
                    'sog':         nav_snap.get('sog', float('nan')),
                    'radar_name':  radar_name,
                    'radar_id':    radar_id,
                    'rot_period':  rotation_period_ms,
                    'ais_targets': [
                        {'mmsi': t.mmsi, 'ship_name': t.ship_name,
                         'lat': t.lat, 'lon': t.lon,
                         'sog': t.sog, 'cog': t.cog}
                        for t in nav_snap.get('ais_targets', [])
                    ],
                })
        except Exception as e:
            self._stats['write_errors'] += 1
            log.error("HDF5 write error frame %d: %s", frame, e)

    # ------------------------------------------------------------------ #
    def _open_new_file(self, timestamp_ms: int):
        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        name = dt.strftime('radar_log_%Y%m%d_%H%M%S.h5')
        self._current_file = os.path.join(self._dir, name)
        self._frame_count = 0
        with h5py.File(self._current_file, 'w'):
            pass  # create empty file
        self._stats['files_created'] += 1
        log.info("New log file: %s", self._current_file)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _write_radar_data(grp, polar_grid, polar_grid_raw,
                          bearing_deg, range_m, timestamp_ms):
        rd = grp.create_group('radar_data')

        rd.create_dataset('polar_grid', data=polar_grid,
                          dtype=np.uint8, compression='gzip', compression_opts=1)
        rd.create_dataset('polar_grid_raw', data=polar_grid_raw,
                          dtype=np.uint8, compression='gzip', compression_opts=1)

        rd.create_dataset('timestamp', data=np.int64(timestamp_ms))
        dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
        ts_str = dt.strftime('%Y-%m-%d %H:%M:%S')
        rd.create_dataset('timestamp_str',
                          data=np.bytes_(ts_str.encode('ascii')))

        rd.create_dataset('bearing_deg', data=bearing_deg.astype(np.float32))

        # Range array: linear spacing from 0 to range_m over SPOKE_LEN samples
        range_arr = np.linspace(0, range_m, SPOKE_LEN, dtype=np.float32)
        rd.create_dataset('range_meters', data=range_arr)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _write_platform(grp, nav: dict):
        pl = grp.create_group('platform')

        def _d(name, value):
            try:
                v = float(value)
            except (TypeError, ValueError):
                v = 0.0
            if math.isnan(v):
                v = 0.0
            pl.create_dataset(name, data=np.float64(v))

        _d('latitude',     nav['lat'])
        _d('longitude',    nav['lon'])
        _d('heading_true', nav['heading'])
        _d('cog',          nav['cog'])
        sog = float(nav['sog']) if nav['sog'] is not None else 0.0
        if math.isnan(sog):
            sog = 0.0
        _d('speed_knots',  sog)
        _d('speed_ms',     sog * 0.514444)
        _d('speed_kmh',    sog * 1.852)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _write_radar_config(grp, range_m, radar_ip, serial_no,
                            rotation_period_ms,
                            radar_name='Navico Halo A', radar_id=0):
        rc = grp.create_group('radar_config')

        def _i(name, v): rc.create_dataset(name, data=np.int32(v))
        def _d(name, v): rc.create_dataset(name, data=np.float64(v))
        def _s(name, v): rc.create_dataset(name, data=np.bytes_(v.encode('ascii')))

        _i('radar_id',           radar_id)
        _s('radar_name',         radar_name)
        _s('radar_type',         radar_name)
        _s('radar_serial',       serial_no or 'N/A')
        _s('radar_ip',           radar_ip or '0.0.0.0')
        _i('spokes',             SPOKES)
        _i('spoke_len_max',      SPOKE_LEN)
        _i('range_meters',       int(range_m))
        _d('pixels_per_meter',   SPOKE_LEN / range_m if range_m > 0 else 0.0)
        _i('gain',               0)   # not available without control channel
        _i('sea_clutter',        0)
        _i('rain_clutter',       0)
        _i('rotation_period_ms', rotation_period_ms)
        _i('doppler_mode',       0)
        _i('doppler_threshold',  0)
        _i('doppler_count',      0)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _write_ais(grp, targets, own_lat, own_lon):
        ag = grp.create_group('ais_targets')
        n = len(targets)
        ag.create_dataset('count', data=np.int32(n))

        if n == 0:
            return

        def _arr_i(name, vals): ag.create_dataset(name, data=np.array([int(v) for v in vals], dtype=np.int32))
        def _arr_d(name, vals): ag.create_dataset(name, data=np.array([float(v) for v in vals], dtype=np.float64))

        _arr_i('mmsi',       [t.mmsi        for t in targets])
        _arr_i('class',      [t.cls         for t in targets])
        _arr_i('nav_status', [t.nav_status  for t in targets])
        _arr_d('sog',        [t.sog         for t in targets])
        _arr_d('cog',        [t.cog         for t in targets])
        _arr_d('hdg',        [t.hdg         for t in targets])
        _arr_d('lat',        [t.lat         for t in targets])
        _arr_d('lon',        [t.lon         for t in targets])
        _arr_i('rot',        [t.rot         for t in targets])
        _arr_i('ship_type',  [t.ship_type   for t in targets])
        _arr_i('imo',        [t.imo         for t in targets])

        # Range and bearing from own position
        def _range_bearing(tlat, tlon):
            if math.isnan(own_lat) or math.isnan(own_lon):
                return float('nan'), float('nan')
            if math.isnan(tlat) or math.isnan(tlon):
                return float('nan'), float('nan')
            dlat = math.radians(tlat - own_lat)
            dlon = math.radians(tlon - own_lon)
            a = (math.sin(dlat / 2) ** 2
                 + math.cos(math.radians(own_lat))
                 * math.cos(math.radians(tlat))
                 * math.sin(dlon / 2) ** 2)
            dist_nm = 2 * math.asin(math.sqrt(a)) * 180 * 60 / math.pi
            bearing = math.degrees(math.atan2(
                math.sin(math.radians(tlon - own_lon)) * math.cos(math.radians(tlat)),
                math.cos(math.radians(own_lat)) * math.sin(math.radians(tlat))
                - math.sin(math.radians(own_lat)) * math.cos(math.radians(tlat))
                * math.cos(math.radians(tlon - own_lon))
            )) % 360
            return dist_nm, bearing

        ranges, bearings = zip(*[_range_bearing(t.lat, t.lon) for t in targets]) if targets else ([], [])
        _arr_d('range_nm', list(ranges))
        _arr_d('bearing',  list(bearings))

        # CPA not computed (would require track history)
        _arr_i('cpa_valid',   [0] * n)
        _arr_d('tcpa',        [float('nan')] * n)
        _arr_d('cpa',         [float('nan')] * n)
        _arr_i('alarm_state', [0] * n)

        # Fixed-length string arrays
        dt_cs = h5py.string_dtype(length=8)
        dt_sn = h5py.string_dtype(length=21)
        ag.create_dataset('callsign',  data=np.array(
            [t.callsign.ljust(8)[:8].encode('ascii', 'replace') for t in targets],
            dtype=dt_cs))
        ag.create_dataset('ship_name', data=np.array(
            [t.ship_name.ljust(21)[:21].encode('ascii', 'replace') for t in targets],
            dtype=dt_sn))
