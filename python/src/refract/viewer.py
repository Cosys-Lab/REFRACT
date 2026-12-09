"""Interactive viewer for a REFRACT recording.

Panels: PPI (left), vessel track with AIS targets (top right), B-scope
(middle right), frame information (bottom right). A slider and buttons scrub
through all frames of all files of the recording.

Keys: Left/Right step one frame, PageUp/PageDown ten frames, Home/End jump to
the first/last frame, Space play/pause, r toggles raw/display-mapped grid,
n toggles North-up/head-up.
"""
import os

import numpy as np

from .io import METERS_PER_NM, open_run
from .ppi import (CARDINALS, ais_xy, draw_ppi_overlay, format_range, frame_rotation,
                  radar_colormap, rotate_grid, scan_convert_grid, select_grid)

BG = '#0d0d0d'
FG = '0.75'


def _na(value, fmt):
    return 'n/a' if value is None or not np.isfinite(value) else format(value, fmt)


class Viewer:
    """Frame scrubber. ``Viewer(path).show()`` opens the window.

    ``path`` is a recording folder, a single file, a list of files or an
    already opened :class:`refract.io.Run`.
    """

    def __init__(self, path, start=0, size=768, use_raw=True, north_up=True, heading_offset=0.0,
                 fps=10, interactive=True):
        import matplotlib.pyplot as plt
        self.plt = plt
        self.run = path if hasattr(path, 'track') else open_run(path)
        self.size = size
        self.use_raw = use_raw
        self.north_up = north_up
        self.heading_offset = heading_offset
        self.fps = fps
        self.idx = int(np.clip(start, 0, len(self.run) - 1))
        self.playing = False
        self._overlay_key = None
        self._overlay = []
        self._build(interactive)
        self.show_frame(self.idx)

    # ------------------------------------------------------------------ #
    def _build(self, interactive):
        plt = self.plt
        fig = plt.figure(figsize=(15, 8.2), facecolor=BG)
        self.fig = fig
        title = os.path.basename(os.path.dirname(os.path.abspath(self.run.files[0])))
        if fig.canvas.manager is not None:
            fig.canvas.manager.set_window_title(f'REFRACT viewer - {title}')

        # PPI
        self.ax_ppi = fig.add_axes((0.01, 0.13, 0.46, 0.84), facecolor='black')
        self.ax_ppi.set_aspect('equal')
        self.ax_ppi.axis('off')
        self.im_ppi = self.ax_ppi.imshow(np.zeros((2, 2)), cmap=radar_colormap(), vmin=0, vmax=255,
                                         origin='upper', interpolation='nearest')
        self.ppi_ais = self.ax_ppi.scatter([], [], s=40, facecolors='none', edgecolors='cyan',
                                           lw=1.2, zorder=4)
        self.ppi_cog, = self.ax_ppi.plot([], [], '-', color='cyan', lw=1.2, zorder=4)
        self.ppi_hdg, = self.ax_ppi.plot([], [], '-', color='yellow', lw=1.2, zorder=4)
        self.ax_ppi.plot(0, 0, '+', color='yellow', ms=12, mew=1.5, zorder=5)
        self.ppi_title = self.ax_ppi.set_title('', color=FG, fontsize=10)

        # Track
        track = self.run.track
        self.ax_map = fig.add_axes((0.52, 0.58, 0.46, 0.38), facecolor='#101820')
        self._style(self.ax_map)
        self.ax_map.plot(track['longitude'], track['latitude'], '-', color='0.35', lw=1)
        self.map_trail, = self.ax_map.plot([], [], '-', color='#3399ff', lw=1.8)
        self.map_cover, = self.ax_map.plot([], [], '-', color='#2a6', lw=0.8)
        self.map_ais = self.ax_map.scatter([], [], marker='^', s=30, c='#ff9900', zorder=4)
        self.map_vessel, = self.ax_map.plot([], [], 'o', color='yellow', ms=8, zorder=5)
        self.ax_map.set_xlabel('Longitude [deg]', color=FG, fontsize=8)
        self.ax_map.set_ylabel('Latitude [deg]', color=FG, fontsize=8)
        lat0 = np.nanmean(track['latitude']) if np.any(np.isfinite(track['latitude'])) else 0.0
        self.ax_map.set_aspect(1.0 / np.cos(np.radians(lat0)), adjustable='box')
        self.ax_map.ticklabel_format(useOffset=False)
        if np.any(np.isfinite(track['latitude'])):
            pad = 0.01
            self.ax_map.set_xlim(np.nanmin(track['longitude']) - pad, np.nanmax(track['longitude']) + pad)
            self.ax_map.set_ylim(np.nanmin(track['latitude']) - pad, np.nanmax(track['latitude']) + pad)
        self.ax_map.set_autoscale_on(False)

        # B-scope
        self.ax_b = fig.add_axes((0.55, 0.30, 0.43, 0.22), facecolor='black')
        self._style(self.ax_b)
        self.im_b = self.ax_b.imshow(np.zeros((2, 2)), cmap=radar_colormap(), vmin=0, vmax=255,
                                     origin='lower', aspect='auto', interpolation='nearest')
        self.ax_b.set_xticks(range(0, 360, 45), CARDINALS)
        self.ax_b.set_ylabel('Range [m]', color=FG, fontsize=8)

        # Info
        self.ax_info = fig.add_axes((0.52, 0.13, 0.46, 0.13), facecolor=BG)
        self.ax_info.axis('off')
        self.info = self.ax_info.text(0, 1, '', va='top', ha='left', family='monospace',
                                      fontsize=8.5, color='#99ff99')

        if not interactive:
            return

        from matplotlib.widgets import Button, Slider
        ax_slider = fig.add_axes((0.08, 0.06, 0.84, 0.03), facecolor='#303030')
        self.slider = Slider(ax_slider, 'Frame', 0, max(len(self.run) - 1, 1), valinit=self.idx,
                             valstep=1, color='#00aa00')
        self.slider.label.set_color(FG)
        self.slider.valtext.set_color(FG)
        self.slider.on_changed(lambda val: self.show_frame(int(val)))

        self.buttons = []
        specs = [('|<', lambda e: self.goto(0)), ('<<', lambda e: self.step(-10)),
                 ('<', lambda e: self.step(-1)), ('Play', lambda e: self.toggle_play()),
                 ('>', lambda e: self.step(1)), ('>>', lambda e: self.step(10)),
                 ('>|', lambda e: self.goto(len(self.run) - 1)),
                 ('Raw', lambda e: self.toggle_raw()),
                 ('N-up', lambda e: self.toggle_north_up())]
        for cnt, (label, callback) in enumerate(specs):
            ax_button = fig.add_axes((0.27 + cnt * 0.052, 0.01, 0.048, 0.035))
            button = Button(ax_button, label, color='#303030', hovercolor='#505050')
            button.label.set_color(FG)
            button.on_clicked(callback)
            self.buttons.append(button)
        self.button_play = self.buttons[3]
        self.button_raw = self.buttons[7]
        self.button_north = self.buttons[8]

        self.timer = fig.canvas.new_timer(interval=int(1000 / self.fps))
        self.timer.add_callback(self._tick)
        fig.canvas.mpl_connect('key_press_event', self._on_key)

    @staticmethod
    def _style(ax):
        ax.tick_params(colors=FG, labelsize=7)
        for spine in ax.spines.values():
            spine.set_color('0.3')

    # ------------------------------------------------------------------ #
    def show_frame(self, idx):
        """Draw frame ``idx`` (index over the whole recording)."""
        self.idx = int(np.clip(idx, 0, len(self.run) - 1))
        frame = self.run[self.idx]
        rd, pl, rc, ais = frame['radar_data'], frame['platform'], frame['radar_config'], frame['ais']

        # PPI: rotation is added to the stored bow-relative bearings; a true
        # bearing is shown at (true + delta)
        rotation = frame_rotation(frame, self.north_up, self.heading_offset)
        delta = rotation - frame_rotation(frame, True, self.heading_offset)
        grid = rotate_grid(select_grid(frame, self.use_raw), rd['bearing_deg'], rotation)
        img, max_range = scan_convert_grid(grid, rd['bearing_deg'], rd['range_meters'], self.size)
        self.im_ppi.set_data(img)
        if (max_range, self.north_up) != self._overlay_key:
            for artist in self._overlay:
                artist.remove()
            self._overlay = draw_ppi_overlay(self.ax_ppi, max_range, self.north_up)
            self.im_ppi.set_extent((-max_range, max_range, -max_range, max_range))
            self._overlay_key = (max_range, self.north_up)
        x_ais, y_ais = ais_xy(frame, rotation, heading_offset=self.heading_offset)
        inside = np.hypot(x_ais, y_ais) <= max_range
        self.ppi_ais.set_offsets(np.column_stack((x_ais[inside], y_ais[inside])))
        self._arrow(self.ppi_cog, pl['cog'] + delta, 0.25 * max_range, pl['speed_knots'] > 0.5)
        self._arrow(self.ppi_hdg, pl['heading_true'] + self.heading_offset + delta, 0.18 * max_range,
                    True)
        self.ppi_title.set_text(f"{format_range(max_range)}  |  {rd['timestamp_str']} UTC  |  "
                                f"{'North-up' if self.north_up else 'Head-up'}")

        # B-scope, same orientation as the PPI
        self.im_b.set_data(grid.T)
        self.im_b.set_extent((0, 360, rd['range_meters'][0], rd['range_meters'][-1]))
        self.ax_b.set_xticks(range(0, 360, 45), CARDINALS if self.north_up else range(0, 360, 45))

        # Track
        track = self.run.track
        self.map_trail.set_data(track['longitude'][:self.idx + 1], track['latitude'][:self.idx + 1])
        lat, lon = pl['latitude'], pl['longitude']
        self.map_vessel.set_data([lon], [lat])
        if np.isfinite(lat):
            theta = np.linspace(0, 2 * np.pi, 121)
            dlat = max_range * np.cos(theta) / 111320.0
            dlon = max_range * np.sin(theta) / (111320.0 * np.cos(np.radians(lat)))
            self.map_cover.set_data(lon + dlon, lat + dlat)
        if ais['count'] > 0:
            self.map_ais.set_offsets(np.column_stack((ais['lon'], ais['lat'])))
        else:
            self.map_ais.set_offsets(np.zeros((0, 2)))

        # Info
        names = [n for n in ais['ship_name'] if n]
        self.info.set_text('\n'.join([
            f"Frame {self.idx} of 0-{len(self.run) - 1}   {frame['file']} / {frame['group']}",
            f"Time  {rd['timestamp_str']} UTC   Range {rc['range_meters']} m   "
            f"Grid {'raw (linear)' if self.use_raw else 'display-mapped'}",
            f"Lat {_na(lat, '.6f')}  Lon {_na(lon, '.6f')}  SOG {_na(pl['speed_knots'], '.1f')} kn  "
            f"COG {_na(pl['cog'], '.1f')}  HDG {_na(pl['heading_true'], '.1f')} deg",
            f"AIS targets {ais['count']}" + (f": {', '.join(names[:4])}" if names else ''),
        ]))

        if hasattr(self, 'slider') and int(self.slider.val) != self.idx:
            self.slider.eventson = False
            self.slider.set_val(self.idx)
            self.slider.eventson = True
        self.fig.canvas.draw_idle()

    @staticmethod
    def _arrow(line, bearing_deg, length, visible):
        if visible and np.isfinite(bearing_deg):
            b = np.radians(bearing_deg)
            line.set_data([0, length * np.sin(b)], [0, length * np.cos(b)])
        else:
            line.set_data([], [])

    # ------------------------------------------------------------------ #
    def goto(self, idx):
        self.show_frame(idx)

    def step(self, delta):
        self.show_frame(self.idx + delta)

    def toggle_raw(self):
        self.use_raw = not self.use_raw
        self.button_raw.label.set_text('Raw' if self.use_raw else 'Disp')
        self.show_frame(self.idx)

    def toggle_north_up(self):
        self.north_up = not self.north_up
        self.button_north.label.set_text('N-up' if self.north_up else 'H-up')
        self.show_frame(self.idx)

    def toggle_play(self):
        self.playing = not self.playing
        self.button_play.label.set_text('Pause' if self.playing else 'Play')
        if self.playing:
            self.timer.start()
        else:
            self.timer.stop()
        self.fig.canvas.draw_idle()

    def _tick(self):
        if self.idx >= len(self.run) - 1:
            self.toggle_play()
            return
        self.step(1)

    def _on_key(self, event):
        actions = {'right': lambda: self.step(1), 'left': lambda: self.step(-1),
                   'pageup': lambda: self.step(10), 'pagedown': lambda: self.step(-10),
                   'home': lambda: self.goto(0), 'end': lambda: self.goto(len(self.run) - 1),
                   ' ': self.toggle_play, 'r': self.toggle_raw,
                   'n': self.toggle_north_up}
        if event.key in actions:
            actions[event.key]()

    def show(self):
        self.plt.show()


def view(path, **kwargs):
    """Open the interactive viewer on a recording folder or file."""
    viewer = Viewer(path, **kwargs)
    viewer.show()
    return viewer


def export_video(path, output, start=0, stop=None, step=1, fps=10, size=768, use_raw=True,
                 north_up=True, heading_offset=0.0, dpi=100):
    """Render frames ``start:stop:step`` of a recording to a video (.mp4 needs ffmpeg, .gif works without)."""
    from matplotlib import animation
    run = path if hasattr(path, 'track') else open_run(path)
    stop = len(run) if stop is None else min(stop, len(run))
    viewer = Viewer(run, start=start, size=size, use_raw=use_raw, north_up=north_up,
                    heading_offset=heading_offset, interactive=False)
    if output.lower().endswith('.gif'):
        writer = animation.PillowWriter(fps=fps)
    else:
        if not animation.FFMpegWriter.isAvailable():
            raise RuntimeError('ffmpeg not found; install it or export to .gif')
        writer = animation.FFMpegWriter(fps=fps, codec='libx264', extra_args=['-pix_fmt', 'yuv420p'])
    indices = range(start, stop, step)
    with writer.saving(viewer.fig, output, dpi):
        for cnt, idx in enumerate(indices):
            viewer.show_frame(idx)
            writer.grab_frame(facecolor=BG)
            if cnt % 50 == 0:
                print(f'frame {idx + 1}/{stop}')
    viewer.plt.close(viewer.fig)
    print(f'Saved {output} ({len(indices)} frames)')
