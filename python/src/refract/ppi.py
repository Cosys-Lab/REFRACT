"""PPI scan conversion and plotting.

Conventions (shared with the MATLAB package):
    The stored ``bearing_deg`` is relative to the bow (heading-up). A frame is
    shown North-up by rotating it with the vessel heading, see
    :func:`frame_rotation`.
    Displayed angle 0 deg = up, increasing clockwise.
    x = r * sin(angle) (right/East), y = r * cos(angle) (up/North).
    Cartesian image rows run top to bottom, columns left to right, so
    ``img[0, :]`` is the top edge. Pixel centres are ``linspace(-R, R, size)``
    with R the largest range bin.
    Interpolation is bilinear in (bearing, range), periodic in bearing.
    Pixels beyond R are 0.
    A rotation is applied as a circular shift of the spokes by
    ``floor(rotation / spoke_spacing + 0.5)`` rows (spoke spacing 360/2048 deg).
"""
from functools import lru_cache

import numpy as np

from .io import METERS_PER_NM

CARDINALS = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')


# --------------------------------------------------------------------------- #
# Orientation
# --------------------------------------------------------------------------- #
def frame_rotation(frame, north_up=True, heading_offset=0.0):
    """Angle [deg] to add to the stored (bow-relative) bearings for display.

    North-up uses ``heading_true + heading_offset``; when the heading is
    missing, the course over ground is used instead. Head-up returns 0.
    The heading sensor of the data set has a bias of several degrees that
    differs between days (see docs/data_format.md); ``heading_offset``
    corrects for it.
    """
    if not north_up:
        return 0.0
    pl = frame['platform']
    heading = pl.get('heading_true', np.nan)
    if not np.isfinite(heading):
        heading = pl.get('cog', np.nan)
    return float(heading + heading_offset) if np.isfinite(heading) else 0.0


def rotate_grid(grid, bearing_deg, rotation):
    """Rotate a ``[spokes, bins]`` grid by ``rotation`` degrees (circular spoke shift).

    Returns the shifted grid. Requires uniformly spaced, ascending bearings, as
    written by the logger; the bearing vector itself is unchanged.
    """
    if rotation == 0:
        return grid
    spacing = 360.0 / len(bearing_deg)
    shift = int(np.floor(rotation / spacing + 0.5))     # same rounding as MATLAB floor(x + 0.5)
    return np.roll(grid, shift, axis=0)


# --------------------------------------------------------------------------- #
# Scan conversion
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=8)
def _geometry(bearing_bytes, range_bytes, num_cols, size):
    """Interpolation indices and weights; identical for all frames of a recording."""
    bearing_deg = np.frombuffer(bearing_bytes, dtype=np.float64)
    range_m = np.frombuffer(range_bytes, dtype=np.float64)

    # Sort spokes and drop duplicate bearings (first occurrence wins), then pad
    # one spoke on each side so the interpolation wraps through North
    bearing_u, idx_u = np.unique(bearing_deg, return_index=True)
    bearing_p = np.concatenate(([bearing_u[-1] - 360.0], bearing_u, [bearing_u[0] + 360.0]))
    rows_p = np.concatenate(([idx_u[-1]], idx_u, [idx_u[0]]))
    range_u, idx_r = np.unique(range_m, return_index=True)
    max_range = range_u[-1]

    vec = np.linspace(-max_range, max_range, size)
    x_mesh, y_mesh = np.meshgrid(vec, vec[::-1])
    r_query = np.hypot(x_mesh, y_mesh)
    b_query = np.mod(np.degrees(np.arctan2(x_mesh, y_mesh)), 360.0)

    ib = np.clip(np.searchsorted(bearing_p, b_query, side='right') - 1, 0, len(bearing_p) - 2)
    wb = (b_query - bearing_p[ib]) / (bearing_p[ib + 1] - bearing_p[ib])
    ir = np.clip(np.searchsorted(range_u, r_query, side='right') - 1, 0, len(range_u) - 2)
    wr = (r_query - range_u[ir]) / (range_u[ir + 1] - range_u[ir])

    row0, row1 = rows_p[ib], rows_p[ib + 1]
    col0, col1 = idx_r[ir], idx_r[ir + 1]
    flat = [row0 * num_cols + col0, row1 * num_cols + col0,
            row0 * num_cols + col1, row1 * num_cols + col1]
    weights = [(1 - wb) * (1 - wr), wb * (1 - wr), (1 - wb) * wr, wb * wr]
    outside = r_query > max_range
    for w in weights:
        w[outside] = 0.0
    return flat, [w.astype(np.float32) for w in weights], max_range


def scan_convert_grid(grid, bearing_deg, range_m, size=768, rotation=0.0):
    """Bilinear polar-to-Cartesian conversion of a ``[spokes, bins]`` grid.

    ``rotation`` [deg] is added to the bearings. Returns the image
    ``[size, size]`` (float32) and the max range R [m].
    """
    bearing_deg = np.ascontiguousarray(bearing_deg, dtype=np.float64).ravel()
    range_m = np.ascontiguousarray(range_m, dtype=np.float64).ravel()
    grid = rotate_grid(np.asarray(grid), bearing_deg, rotation)
    flat, weights, max_range = _geometry(bearing_deg.tobytes(), range_m.tobytes(), grid.shape[1], size)
    values = grid.ravel().astype(np.float32)
    img = sum(w * values[f] for f, w in zip(flat, weights))
    return img, max_range


def scan_convert(frame, size=768, use_raw=True, north_up=True, heading_offset=0.0):
    """Scan-convert one frame. Returns ``(img [size, size], max_range_m)``."""
    rd = frame['radar_data']
    rotation = frame_rotation(frame, north_up, heading_offset)
    return scan_convert_grid(select_grid(frame, use_raw), rd['bearing_deg'], rd['range_meters'],
                             size, rotation)


def select_grid(frame, use_raw=True):
    """``polar_grid_raw`` (linear, nibble x 17) or ``polar_grid`` (display-mapped)."""
    rd = frame['radar_data']
    return rd['polar_grid_raw'] if use_raw else rd['polar_grid']


# --------------------------------------------------------------------------- #
# Plotting helpers
# --------------------------------------------------------------------------- #
def radar_colormap():
    """Green-on-black colormap used by both the Python and MATLAB viewers."""
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list('refract_green', [(0, 0, 0), (0, 1, 0)], N=256)


def nice_step(max_value, num_rings=4):
    raw = max_value / num_rings
    magnitude = 10 ** np.floor(np.log10(raw))
    candidates = magnitude * np.array([1, 2, 5, 10])
    return float(candidates[np.argmin(np.abs(candidates - raw))])


def format_range(meters):
    if meters >= 1000:
        return f'{meters / 1000:.1f} km'
    return f'{meters:.0f} m'


def ais_xy(frame, rotation=None, north_up=True, heading_offset=0.0):
    """AIS target positions on the PPI [m], in the same orientation as the image.

    AIS bearings are true bearings; on a head-up display they are turned by
    ``rotation - heading``.
    """
    ais = frame['ais']
    if ais['count'] == 0:
        return np.zeros(0), np.zeros(0)
    if rotation is None:
        rotation = frame_rotation(frame, north_up, heading_offset)
    heading = frame_rotation(frame, True, heading_offset)
    r = np.asarray(ais['range_nm'], dtype=float) * METERS_PER_NM
    b = np.radians(np.asarray(ais['bearing'], dtype=float) + rotation - heading)
    return r * np.sin(b), r * np.cos(b)


def draw_ppi_overlay(ax, max_range, north_up=True, color='0.35'):
    """Range rings, bearing lines and direction labels. Returns the artists."""
    artists = []
    theta = np.linspace(0, 2 * np.pi, 361)
    step = nice_step(max_range)
    for radius in np.arange(step, max_range + 1e-6, step):
        artists += ax.plot(radius * np.sin(theta), radius * np.cos(theta), '-', color=color, lw=0.5)
        angle = np.radians(322)
        artists.append(ax.text(radius * np.sin(angle), radius * np.cos(angle), format_range(radius),
                               color='0.6', fontsize=7, ha='right'))
    for bearing in range(0, 360, 30):
        b = np.radians(bearing)
        artists += ax.plot([0, max_range * np.sin(b)], [0, max_range * np.cos(b)], '-',
                           color='0.2', lw=0.5)
    labels = CARDINALS if north_up else ('BOW', '45', '90', '135', '180', '225', '270', '315')
    for cnt, label in enumerate(labels):
        b = np.radians(cnt * 45)
        artists.append(ax.text(1.07 * max_range * np.sin(b), 1.07 * max_range * np.cos(b), label,
                               color='0.7', fontsize=8, fontweight='bold', ha='center', va='center'))
    lim = 1.12 * max_range
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    return artists


def plot_ppi(frame, ax=None, size=768, use_raw=True, north_up=True, heading_offset=0.0,
             show_ais=True):
    """Plot one frame as a PPI (North-up by default). Returns the axes."""
    import matplotlib.pyplot as plt
    if ax is None:
        _, ax = plt.subplots(figsize=(7, 7), facecolor='black')
    ax.set_facecolor('black')
    rotation = frame_rotation(frame, north_up, heading_offset)
    img, max_range = scan_convert(frame, size, use_raw, north_up, heading_offset)
    ax.imshow(img, cmap=radar_colormap(), vmin=0, vmax=255, origin='upper',
              extent=(-max_range, max_range, -max_range, max_range), interpolation='nearest')
    draw_ppi_overlay(ax, max_range, north_up)
    ax.plot(0, 0, '+', color='yellow', ms=12, mew=1.5)
    if show_ais:
        x_ais, y_ais = ais_xy(frame, rotation, heading_offset=heading_offset)
        inside = np.hypot(x_ais, y_ais) <= max_range
        ax.scatter(x_ais[inside], y_ais[inside], s=40, facecolors='none', edgecolors='cyan', lw=1.2)
    ax.set_aspect('equal')
    ax.axis('off')
    rd = frame['radar_data']
    ax.set_title(f"{format_range(frame['radar_config']['range_meters'])}  |  {rd['timestamp_str']} UTC"
                 f"  |  {'North-up' if north_up else 'Head-up'}", color='0.8', fontsize=10)
    return ax


def plot_bscope(frame, ax=None, use_raw=True, north_up=True, heading_offset=0.0):
    """Plot the polar grid as range versus bearing (B-scope). Returns the axes."""
    import matplotlib.pyplot as plt
    if ax is None:
        _, ax = plt.subplots(figsize=(9, 4))
    rd = frame['radar_data']
    grid = rotate_grid(select_grid(frame, use_raw), rd['bearing_deg'],
                       frame_rotation(frame, north_up, heading_offset))
    ax.imshow(grid.T, cmap=radar_colormap(), vmin=0, vmax=255, origin='lower', aspect='auto',
              interpolation='nearest', extent=(0, 360, rd['range_meters'][0], rd['range_meters'][-1]))
    ax.set_xticks(range(0, 360, 45), CARDINALS if north_up else range(0, 360, 45))
    ax.set_xlabel('Bearing' if north_up else 'Angle from bow [deg]')
    ax.set_ylabel('Range [m]')
    return ax
