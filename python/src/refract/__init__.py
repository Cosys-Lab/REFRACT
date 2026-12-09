"""REFRACT: readers and viewers for the REFRACT marine radar data set.

    import refract
    run = refract.open_run('Data/20260627')   # index a recording
    frame = run[100]                           # one rotation
    refract.plot_ppi(frame)
    refract.view('Data/20260627')              # interactive scrubber
"""
from .io import (Run, frame_groups, list_files, load_file, load_frame, open_run, read_frame,
                 read_track)
from .ppi import (frame_rotation, plot_bscope, plot_ppi, radar_colormap, rotate_grid, scan_convert,
                  scan_convert_grid)
from .viewer import Viewer, export_video, view

__version__ = '1.0.0'

__all__ = ['Run', 'Viewer', 'export_video', 'frame_groups', 'list_files', 'load_file',
           'frame_rotation', 'load_frame', 'open_run', 'rotate_grid', 'plot_bscope', 'plot_ppi', 'radar_colormap', 'read_frame',
           'read_track', 'scan_convert', 'scan_convert_grid', 'view']
