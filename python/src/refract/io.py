"""Readers for REFRACT radar HDF5 logs.

A recording is a folder of files ``radar_log_YYYYMMDD_HHMMSS.h5``. Each file
holds up to 50 groups ``/frame_N``, one per antenna rotation. See
``docs/data_format.md`` for the full schema.

The structures returned here mirror the MATLAB package one to one: the same
fields, with snake_case names in Python (as in the HDF5 file) and camelCase
names in MATLAB.
"""
import glob
import os
from collections import OrderedDict
from datetime import datetime, timezone

import h5py
import numpy as np

FILE_PATTERN = 'radar_log_*.h5'
METERS_PER_NM = 1852.0

AIS_NUMERIC_FIELDS = ('mmsi', 'class', 'nav_status', 'sog', 'cog', 'hdg', 'lat',
                      'lon', 'rot', 'ship_type', 'imo', 'range_nm', 'bearing',
                      'cpa_valid', 'tcpa', 'cpa', 'alarm_state')
AIS_STRING_FIELDS = ('callsign', 'ship_name')
RADAR_CONFIG_STRING_FIELDS = ('radar_name', 'radar_type', 'radar_serial', 'radar_ip')


# --------------------------------------------------------------------------- #
# Files and frame groups
# --------------------------------------------------------------------------- #
def list_files(path, recursive=False):
    """Return the sorted list of radar log files under ``path``.

    ``path`` may be a folder, a single ``.h5`` file or a list of files.
    Files are sorted by name, which is chronological (UTC start time).
    """
    if isinstance(path, (list, tuple)):
        return sorted(os.fspath(p) for p in path)
    path = os.fspath(path)
    if os.path.isfile(path):
        return [path]
    if not os.path.isdir(path):
        raise FileNotFoundError(path)
    pattern = os.path.join(path, '**', FILE_PATTERN) if recursive \
        else os.path.join(path, FILE_PATTERN)
    return sorted(glob.glob(pattern, recursive=recursive),
                  key=lambda p: os.path.basename(p))


def frame_groups(h5):
    """Frame group names of an open file, sorted by frame number.

    Early files name groups ``frame_1, frame_2, ..., frame_10`` (no zero
    padding), so a plain string sort would put ``frame_10`` before ``frame_2``.
    """
    names = [k for k in h5.keys() if k.startswith('frame_')]
    return sorted(names, key=lambda k: int(k.split('_', 1)[1]))


# --------------------------------------------------------------------------- #
# Single frames and files
# --------------------------------------------------------------------------- #
def _scalar(ds):
    value = ds[()]
    if isinstance(value, bytes):
        return value.decode('ascii', 'replace').strip()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _strings(ds):
    return [v.decode('ascii', 'replace').strip() for v in ds[()]]


def _time_utc(timestamp_ms):
    return datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)


def _read_radar_data(grp):
    timestamp = int(grp['timestamp'][()])
    return {
        'polar_grid': grp['polar_grid'][()],            # [spokes, bins] uint8
        'polar_grid_raw': grp['polar_grid_raw'][()],    # [spokes, bins] uint8
        'bearing_deg': grp['bearing_deg'][()].astype(np.float64),
        'range_meters': grp['range_meters'][()].astype(np.float64),
        'timestamp': timestamp,                         # Unix time [ms]
        'timestamp_str': _scalar(grp['timestamp_str']),
        'time_utc': _time_utc(timestamp),
    }


def _read_platform(grp):
    platform = {name: float(grp[name][()]) for name in grp.keys()}
    # The logger writes 0 for a missing GPS fix; (0, 0) is not a valid position here
    if platform.get('latitude') == 0.0 and platform.get('longitude') == 0.0:
        platform['latitude'] = np.nan
        platform['longitude'] = np.nan
    return platform


def _read_radar_config(grp):
    return {name: _scalar(grp[name]) for name in grp.keys()}


def _empty_ais():
    ais = {name: np.zeros(0) for name in AIS_NUMERIC_FIELDS}
    ais.update({name: [] for name in AIS_STRING_FIELDS})
    ais['count'] = 0
    return ais


def _read_ais(grp):
    ais = _empty_ais()
    if grp is None:
        return ais
    ais['count'] = int(grp['count'][()])
    if ais['count'] == 0:
        return ais
    for name in AIS_NUMERIC_FIELDS:
        if name in grp:
            ais[name] = grp[name][()]
    for name in AIS_STRING_FIELDS:
        if name in grp:
            ais[name] = _strings(grp[name])
    return ais


def read_frame(h5, group):
    """Read one frame group from an open ``h5py.File``."""
    g = h5[group]
    return {
        'file': os.path.basename(h5.filename),
        'group': group,
        'radar_data': _read_radar_data(g['radar_data']),
        'platform': _read_platform(g['platform']),
        'radar_config': _read_radar_config(g['radar_config']),
        'ais': _read_ais(g.get('ais_targets')),
    }


def load_frame(path, group):
    """Load one frame, e.g. ``load_frame('radar_log_..._080938.h5', 'frame_00020')``."""
    with h5py.File(path, 'r') as h5:
        return read_frame(h5, group)


def load_file(path, frames=None):
    """Load all frames (or the frame indices in ``frames``) of one file.

    Returns a dict with ``file``, ``num_frames``, ``timestamps`` (Unix ms) and
    ``frames``, a list of frame dicts with the groups ``radar_data``,
    ``platform``, ``radar_config`` and ``ais``.
    """
    with h5py.File(path, 'r') as h5:
        groups = frame_groups(h5)
        if frames is not None:
            groups = [groups[idx] for idx in np.atleast_1d(frames)]
        loaded = [read_frame(h5, group) for group in groups]
    return {
        'file': os.path.basename(path),
        'num_frames': len(loaded),
        'timestamps': np.array([f['radar_data']['timestamp'] for f in loaded], dtype=np.int64),
        'frames': loaded,
    }


# --------------------------------------------------------------------------- #
# Whole recordings
# --------------------------------------------------------------------------- #
TRACK_FIELDS = (
    ('timestamp', 'radar_data/timestamp'),
    ('latitude', 'platform/latitude'),
    ('longitude', 'platform/longitude'),
    ('heading_true', 'platform/heading_true'),
    ('cog', 'platform/cog'),
    ('speed_knots', 'platform/speed_knots'),
    ('range_setting', 'radar_config/range_meters'),
    ('ais_count', 'ais_targets/count'),
)


class Run:
    """Index over all frames of a recording (one folder, a file, or a list of files).

    Building the index reads only the scalar navigation fields, so it is fast
    even for long recordings. Frames are loaded on demand::

        run = refract.open_run('Data/20260627')
        len(run)              # number of frames
        frame = run[100]      # frame dict, same layout as load_file
        run.track['latitude'] # per-frame navigation arrays
    """

    def __init__(self, path, recursive=False, cache_size=8):
        self.files = list_files(path, recursive=recursive)
        if not self.files:
            raise FileNotFoundError(f'No {FILE_PATTERN} files in {path}')
        self._cache = OrderedDict()
        self._cache_size = cache_size

        file_idx, groups, columns = [], [], {name: [] for name, _ in TRACK_FIELDS}
        for cnt_file, path_file in enumerate(self.files):
            try:
                h5 = h5py.File(path_file, 'r')
            except OSError:
                continue                         # unreadable or truncated file
            with h5:
                for group in frame_groups(h5):
                    g = h5[group]
                    for name, sub in TRACK_FIELDS:
                        columns[name].append(g[sub][()] if sub in g else np.nan)
                    file_idx.append(cnt_file)
                    groups.append(group)
        self.file_index = np.array(file_idx, dtype=np.int64)
        self.groups = groups
        track = {name: np.asarray(vals, dtype=np.float64) for name, vals in columns.items()}
        track['timestamp'] = np.asarray(columns['timestamp'], dtype=np.int64)
        missing = (track['latitude'] == 0) & (track['longitude'] == 0)
        track['latitude'][missing] = np.nan
        track['longitude'][missing] = np.nan
        self.track = track

    def __len__(self):
        return len(self.groups)

    def __getitem__(self, idx):
        return self.load_frame(idx)

    def load_frame(self, idx):
        idx = int(idx) % len(self)
        if idx in self._cache:
            self._cache.move_to_end(idx)
            return self._cache[idx]
        frame = load_frame(self.files[self.file_index[idx]], self.groups[idx])
        frame['index'] = idx
        self._cache[idx] = frame
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return frame

    def summary(self):
        """Short text description of the recording."""
        ts = self.track['timestamp']
        t0, t1 = _time_utc(ts.min()), _time_utc(ts.max())
        ranges = sorted(set(int(r) for r in self.track['range_setting'] if np.isfinite(r)))
        lines = [
            f'{len(self.files)} files, {len(self)} frames',
            f'{t0:%Y-%m-%d %H:%M:%S} to {t1:%H:%M:%S} UTC ({(ts.max() - ts.min()) / 60e3:.1f} min)',
            f'range settings [m]: {ranges}',
            f'max AIS targets per frame: {int(np.nanmax(self.track["ais_count"]))}',
        ]
        return '\n'.join(lines)


def open_run(path, recursive=False):
    """Open a recording for random access. See :class:`Run`."""
    return Run(path, recursive=recursive)


def read_track(path, recursive=False):
    """Per-frame navigation arrays of a recording (no radar data is read)."""
    return Run(path, recursive=recursive).track
