"""
Live radar PPI display — updates every time a new frame is logged.
Runs on the main thread via FuncAnimation.
"""
import math
import time
import threading

import numpy as np
import matplotlib
for _backend in ('TkAgg', 'Qt5Agg', 'Qt6Agg', 'GTK4Agg', 'GTK3Agg', 'wxAgg'):
    try:
        matplotlib.use(_backend)
        import matplotlib.pyplot as plt
        plt.figure(); plt.close()
        break
    except Exception:
        continue
else:
    import matplotlib.pyplot as plt

import matplotlib.gridspec as gridspec
from matplotlib.animation import FuncAnimation
from matplotlib.patches import Circle
from matplotlib.colors import LinearSegmentedColormap

RADAR_CMAP = LinearSegmentedColormap.from_list(
    'radar', ['#000010', '#001040', '#004000', '#00c000',
              '#c0c000', '#ff8000', '#ff0000', '#ffffff'])

PPI_SIZE = 600
NO_DATA_TIMEOUT = 15   # seconds with no new frame before showing warning


def polar_to_cartesian(polar_grid: np.ndarray, size: int = PPI_SIZE) -> np.ndarray:
    n_spokes, n_range = polar_grid.shape
    half = size // 2
    ax = np.linspace(-half, half, size)
    xx, yy = np.meshgrid(ax, -ax)
    r_norm = np.sqrt(xx**2 + yy**2) / half
    theta  = np.degrees(np.arctan2(xx, yy)) % 360.0
    s_idx  = (theta * n_spokes / 360.0).astype(np.int32) % n_spokes
    r_idx  = (r_norm * n_range).astype(np.int32)
    valid  = r_idx < n_range
    img    = np.zeros((size, size), dtype=np.uint8)
    img[valid] = polar_grid[s_idx[valid], r_idx[valid]]
    return img


# ── Live buffer ────────────────────────────────────────────────────────────

class LiveBuffer:
    """Thread-safe single-slot buffer; producer overwrites, consumer reads once."""

    def __init__(self):
        self._lock    = threading.Lock()
        self._data    = None
        self._updated = False

    def update(self, data: dict):
        with self._lock:
            self._data    = data
            self._updated = True

    def get_if_updated(self):
        with self._lock:
            if self._updated and self._data is not None:
                self._updated = False
                return dict(self._data)
        return None


# ── Live visualizer ────────────────────────────────────────────────────────

class LiveVisualizer:
    """
    Call run() from the main thread.  Blocks until the window is closed.
    Pass radar and logger references for live health monitoring.
    """

    def __init__(self, live_buf: LiveBuffer, on_close=None,
                 radar=None, logger=None):
        self._buf             = live_buf
        self._on_close        = on_close
        self._radar           = radar
        self._logger          = logger
        self._frame_no        = 0
        self._last_frame_time = None
        self._last_d          = None
        self._nodata_txt      = None
        self._build_ui()

    def _build_ui(self):
        self.fig = plt.figure(figsize=(14, 7), facecolor='#101010')
        self.fig.canvas.manager.set_window_title('Radar Live View')

        gs = gridspec.GridSpec(2, 2, figure=self.fig,
                               left=0.04, right=0.96,
                               top=0.93, bottom=0.06,
                               wspace=0.08, hspace=0.35)

        self.ax_ppi  = self.fig.add_subplot(gs[:, 0], facecolor='black')
        self.ax_ppi.set_aspect('equal')
        self.ax_ppi.axis('off')

        self.ax_info = self.fig.add_subplot(gs[0, 1], facecolor='#101010')
        self.ax_info.axis('off')

        self.ax_hist = self.fig.add_subplot(gs[1, 1], facecolor='#101010')

        self.title = self.fig.suptitle('Waiting for radar data …',
                                       color='white', fontsize=11,
                                       fontfamily='monospace')

        blank = np.zeros((PPI_SIZE, PPI_SIZE), dtype=np.uint8)
        self.im = self.ax_ppi.imshow(blank, cmap=RADAR_CMAP,
                                     vmin=0, vmax=255,
                                     origin='upper',
                                     interpolation='nearest',
                                     extent=[-1, 1, -1, 1])
        self.ax_ppi.set_xlim(-1.15, 1.15)
        self.ax_ppi.set_ylim(-1.15, 1.15)

        # No-data overlay on the PPI — shown when radar goes silent
        self._nodata_txt = self.ax_ppi.text(
            0, 0, '⚠  NO RADAR DATA',
            color='#ff3333', fontsize=16, fontweight='bold',
            ha='center', va='center', fontfamily='monospace',
            zorder=10, visible=False,
            bbox=dict(facecolor='#000000cc', edgecolor='#ff3333',
                      boxstyle='round,pad=0.5'))

        self.fig.canvas.mpl_connect('close_event', self._on_window_close)

    def _on_window_close(self, event):
        if self._on_close:
            self._on_close()

    def _get_health(self):
        """
        Returns (radar_st, sniff_st, hdf5_st, gps_st) where each is
        (severity, color, text).  severity: 'ok', 'warn', 'error'.
        """
        now = time.time()

        # Radar data freshness
        if self._last_frame_time is None:
            radar_st = ('warn', '#ffaa00', 'WAITING')
        elif now - self._last_frame_time > NO_DATA_TIMEOUT:
            secs = int(now - self._last_frame_time)
            radar_st = ('error', '#ff3333', f'NO DATA  {secs}s ago')
        else:
            radar_st = ('ok', '#00ff88', f'OK  {self._frame_no} frames')

        # Sniffer restarts
        restarts = self._radar.stats.get('sniffer_restarts', 0) if self._radar else 0
        if restarts == 0:
            sniff_st = ('ok', '#00ff88', 'OK')
        else:
            sniff_st = ('warn', '#ffaa00', f'RESTARTED {restarts}×')

        # HDF5 write errors
        write_err = self._logger.stats.get('write_errors', 0) if self._logger else 0
        files     = self._logger.stats.get('files_created', 0) if self._logger else 0
        if write_err == 0:
            hdf5_st = ('ok', '#00ff88', f'OK  {files} files')
        else:
            hdf5_st = ('error', '#ff3333', f'{write_err} WRITE ERRORS')

        # GPS fix
        d   = self._last_d
        lat = float(d.get('lat', 0) or 0) if d else 0.0
        lon = float(d.get('lon', 0) or 0) if d else 0.0
        if d and not math.isnan(lat) and (lat != 0.0 or lon != 0.0):
            gps_st = ('ok', '#00ff88', f'{lat:.3f}°  {lon:.3f}°')
        else:
            gps_st = ('warn', '#ffaa00', 'NO FIX')

        return radar_st, sniff_st, hdf5_st, gps_st

    def _update(self, _tick):
        data = self._buf.get_if_updated()
        now  = time.time()

        if data is not None:
            self._last_frame_time = now
            self._frame_no += 1
            self._last_d = data
            self._draw_ppi(data)
            self._draw_hist(data)

        # Always refresh health — status changes even when no new frame arrives
        radar_st, sniff_st, hdf5_st, gps_st = self._get_health()
        any_error = any(s[0] == 'error' for s in (radar_st, sniff_st, hdf5_st, gps_st))
        any_warn  = any(s[0] == 'warn'  for s in (radar_st, sniff_st, hdf5_st, gps_st))

        # No-data overlay on PPI
        show_nodata = (self._last_frame_time is not None
                       and now - self._last_frame_time > NO_DATA_TIMEOUT)
        self._nodata_txt.set_visible(show_nodata)

        if self._last_d is not None:
            self._draw_info(self._last_d, radar_st, sniff_st, hdf5_st, gps_st)

        # Title text and colour reflect worst health state
        title_color = '#ff3333' if any_error else ('#ffaa00' if any_warn else 'white')
        self.title.set_color(title_color)
        if data is not None:
            self.title.set_text(
                f"LIVE  —  {data.get('timestamp','?')}  —  "
                f"range {data['range_m']/1000:.1f} km  —  frame {self._frame_no}")

    def _draw_ppi(self, d):
        ax = self.ax_ppi
        self.im.set_data(polar_to_cartesian(d['polar_grid']))

        for artist in list(ax.patches) + list(ax.lines):
            artist.remove()
        for txt in list(ax.texts):
            if txt is not self._nodata_txt:
                txt.remove()

        for frac in [0.25, 0.5, 0.75, 1.0]:
            ax.add_patch(Circle((0, 0), frac, fill=False,
                                color='#00ff0033', linewidth=0.6))
            r_km = d['range_m'] * frac / 1000
            ax.text(0, frac + 0.02, f'{r_km:.1f} km',
                    color='#00ff0066', fontsize=6, ha='center', va='bottom')

        for label, (x, y) in [('N',(0,1.05)),('S',(0,-1.10)),
                               ('E',(1.08,0)),('W',(-1.12,0))]:
            ax.text(x, y, label, color='#666666', fontsize=8,
                    ha='center', va='center')

        hdg = d.get('heading', 0)
        if hdg and not math.isnan(hdg):
            hr = math.radians(hdg)
            ax.annotate('', xy=(0.20*math.sin(hr), 0.20*math.cos(hr)),
                        xytext=(0, 0),
                        arrowprops=dict(arrowstyle='->', color='cyan', lw=1.5))

        ais = d.get('ais_targets', [])
        for t in ais:
            tlat = t.get('lat', float('nan'))
            tlon = t.get('lon', float('nan'))
            if math.isnan(tlat) or math.isnan(tlon):
                continue
            own_lat = d.get('lat', 0) or 0
            own_lon = d.get('lon', 0) or 0
            if own_lat == 0 and own_lon == 0:
                continue
            dx_m = math.radians(tlon - own_lon) * 6371000 * math.cos(math.radians(own_lat))
            dy_m = math.radians(tlat - own_lat) * 6371000
            x_n  = dx_m / d['range_m']
            y_n  = dy_m / d['range_m']
            if abs(x_n) > 1.05 or abs(y_n) > 1.05:
                continue
            ax.plot(x_n, y_n, 's', color='yellow', markersize=5, zorder=5)
            name = t.get('ship_name', '') or str(t.get('mmsi', ''))
            ax.text(x_n + 0.03, y_n, name[:10],
                    color='yellow', fontsize=5, va='center', zorder=5)

    def _draw_hist(self, d):
        ax = self.ax_hist
        ax.cla()
        ax.set_facecolor('#101010')
        energy = d['polar_grid'].mean(axis=1)
        ax.plot(energy, np.arange(len(energy)), color='#00cc44', linewidth=0.6)
        ax.set_xlabel('Mean intensity', color='#888888', fontsize=7)
        ax.set_ylabel('Spoke', color='#888888', fontsize=7)
        ax.set_title('Spoke energy', color='#888888', fontsize=8)
        ax.tick_params(colors='#555555', labelsize=6)
        for spine in ax.spines.values():
            spine.set_color('#333333')
        ax.set_xlim(left=0)
        ax.invert_yaxis()

    def _draw_info(self, d, radar_st, sniff_st, hdf5_st, gps_st):
        ax = self.ax_info
        ax.cla()
        ax.axis('off')

        def _na(v, fmt='.4f'):
            try:
                return f'{float(v):{fmt}}' if not math.isnan(float(v)) else 'n/a'
            except Exception:
                return 'n/a'

        nav_lines = [
            f"Radar  : {d.get('radar_name','?')}",
            f"Range  : {d['range_m']/1000:.1f} km",
            f"Rot    : {d.get('rot_period','?')} ms",
            f"Time   : {d.get('timestamp','?')}",
            '',
            f"Lat    : {_na(d.get('lat', float('nan')))} °",
            f"Lon    : {_na(d.get('lon', float('nan')))} °",
            f"Hdg    : {_na(d.get('heading', float('nan')), '.1f')} °",
            f"COG    : {_na(d.get('cog', float('nan')), '.1f')} °",
            f"SOG    : {_na(d.get('sog', float('nan')), '.1f')} kn",
            f"AIS    : {len(d.get('ais_targets', []))} targets",
        ]
        for i, line in enumerate(nav_lines):
            ax.text(0.02, 1 - i * 0.068, line,
                    color='#00ff88', fontsize=9, fontfamily='monospace',
                    transform=ax.transAxes, va='top')

        # Status section
        y0 = 0.26
        ax.text(0.02, y0 + 0.05, '── STATUS ──',
                color='#555555', fontsize=7, fontfamily='monospace',
                transform=ax.transAxes, va='top')

        for i, (label, st) in enumerate([
            ('RADAR  ', radar_st),
            ('SNIFFER', sniff_st),
            ('HDF5   ', hdf5_st),
            ('GPS    ', gps_st),
        ]):
            _, color, text = st
            y = y0 - i * 0.068
            ax.text(0.02, y, f'● {label}', color=color, fontsize=9,
                    fontfamily='monospace', transform=ax.transAxes, va='top')
            ax.text(0.42, y, text, color=color, fontsize=9,
                    fontfamily='monospace', transform=ax.transAxes, va='top')

    def run(self):
        self._anim = FuncAnimation(self.fig, self._update,
                                   interval=500, cache_frame_data=False)
        plt.show()
