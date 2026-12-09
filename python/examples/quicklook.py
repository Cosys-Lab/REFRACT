"""Quick look at a recording: summary, one PPI, one B-scope, the track.

    python examples/quicklook.py <recording folder or .h5 file> [frame]

Without arguments it uses the sample data shipped with the repository.
"""
import os
import sys

import matplotlib.pyplot as plt
import numpy as np

import refract

HERE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '..', 'sample_data', 'run_20260627')
idx_frame = int(sys.argv[2]) if len(sys.argv) > 2 else 0

# Index the recording; this reads only the navigation scalars
run = refract.open_run(path)
print(run.summary())

# One frame: grids are [2048 spokes, 1024 range bins], bearings relative to the bow
frame = run[idx_frame]
rd = frame['radar_data']
print(f"frame {idx_frame}: {frame['file']} / {frame['group']}, {rd['time_utc']:%Y-%m-%d %H:%M:%S} UTC, "
      f"range {frame['radar_config']['range_meters']} m, {frame['ais']['count']} AIS targets")

fig, axes = plt.subplots(1, 3, figsize=(17, 5.5))
refract.plot_ppi(frame, ax=axes[0])
refract.plot_bscope(frame, ax=axes[1])
axes[2].plot(run.track['longitude'], run.track['latitude'], '-', color='0.6')
axes[2].plot(frame['platform']['longitude'], frame['platform']['latitude'], 'o', color='orange')
axes[2].set_aspect(1 / np.cos(np.radians(np.nanmean(run.track['latitude']))))
axes[2].set_xlabel('Longitude [deg]')
axes[2].set_ylabel('Latitude [deg]')
axes[2].set_title('Track')
fig.tight_layout()
plt.show()
