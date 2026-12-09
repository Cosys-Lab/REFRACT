# REFRACT: readers and viewers for a marine radar data set

Python and MATLAB tools to open, browse and plot the **REFRACT** data set: marine
X-band radar recordings (Navico HALO 20) made on board a vessel in the
Oosterschelde, along the Zeeland coast and in the North Sea, with the vessel's
own GPS position, heading and speed, and the AIS reports of the ships around it.
The data set itself is published on Zenodo (see [Citation](#citation)).

The two packages have the same structure and give the same results: the tests of
both compare against one reference file.

![viewer](docs/viewer.png)

## Contents

```
python/        Python package `refract` (readers, PPI scan conversion, viewer, CLI)
matlab/        MATLAB package `+refract` (same functions, camelCase names)
docs/          data_format.md: file format and conventions; dataset_runs.md: per-run statistics
sample_data/   16 frames of a recording (2 files) and 3 frames of the early file format, for tests and examples
logger/        the Linux software that recorded the data (for reference; not needed to use the data)
tools/         scripts that built the sample data, the test reference and the run statistics
```

## Python

Requires Python 3.9+ with numpy, h5py and matplotlib.

```bash
pip install -e python            # from the repository root
refract info  path/to/Data/20260703/run_001_goes_to_roompot
refract view  path/to/Data/20260703/run_001_goes_to_roompot
refract export path/to/run out.mp4 --start 100 --stop 400     # .mp4 needs ffmpeg; .gif works without
```

```python
import refract

run = refract.open_run('Data/20260703/run_001_goes_to_roompot')   # index all frames
print(run.summary())
frame = run[100]                                   # one antenna rotation (0-based)
grid = frame['radar_data']['polar_grid_raw']       # [2048 spokes, 1024 range bins] uint8
lat = run.track['latitude']                        # per-frame navigation, no radar data read

refract.plot_ppi(frame)                            # North-up PPI with AIS targets
img, max_range = refract.scan_convert(frame, size=768)
refract.view(run)                                  # interactive scrubber

data = refract.load_file('radar_log_20260703_074354.h5')   # all frames of one file
```

Without installing, put `python/src` on `PYTHONPATH`. Run the tests with
`pytest python/tests`.

## MATLAB

Tested with R2025a; needs no toolboxes. Add the `matlab` folder (not `+refract`)
to the path.

```matlab
addpath( 'path/to/repo/matlab' );
structRun = refract.openRun( 'Data/20260703/run_001_goes_to_roompot' );
disp( refract.runSummary( structRun ) );
frame = refract.loadRunFrame( structRun, 101 );    % 1-based
grid = frame.radarData.polarGridRaw;               % [2048 x 1024] uint8

refract.plotPpi( frame );
[ imagePpi, maxRange ] = refract.scanConvert( frame );
viewer = refract.viewRun( structRun );             % interactive scrubber
refract.exportVideo( structRun, 'run.mp4', struct( 'idxFrames', 1 : 300 ) );

data = refract.loadFile( 'radar_log_20260703_074354.h5' );
```

See `matlab/examples/` for scripts. Run the tests from the `matlab` folder with
`runtests( 'tests' )`.

## Function overview

| Task | Python `refract.` | MATLAB `refract.` |
|---|---|---|
| List the files of a recording | `list_files(path)` | `listFiles( path )` |
| Load one file | `load_file(path)` | `loadFile( path )` |
| Load one frame | `load_frame(path, group)` | `loadFrame( path, group )` |
| Index a recording | `open_run(path)` → `Run` | `openRun( path )` |
| Frame *i* of a recording | `run[i]` | `loadRunFrame( structRun, i )` |
| Navigation of all frames | `run.track` / `read_track(path)` | `structRun.track` |
| Summary | `run.summary()` | `runSummary( structRun )` |
| Polar to Cartesian | `scan_convert(frame)`, `scan_convert_grid(...)` | `scanConvert( frame )`, `scanConvertGrid( ... )` |
| Rotation for North-up | `frame_rotation(frame)`, `rotate_grid(...)` | `frameRotation( frame )`, `rotateGrid( ... )` |
| Plots | `plot_ppi(frame)`, `plot_bscope(frame)` | `plotPpi( frame )`, `plotBscope( frame )` |
| Interactive viewer | `view(path)` / `Viewer` | `viewRun( path )` |
| Video | `export_video(path, out)` | `exportVideo( path, out )` |

Options: `size`, `use_raw`, `north_up`, `heading_offset` in Python; the fields
`sizeImage`, `doRaw`, `doNorthUp`, `headingOffset` of an options struct in MATLAB.

## Viewer

Both viewers show the PPI (left), the track of the whole recording with the
radar coverage and AIS targets (top right), the B-scope, i.e. range against bearing
(middle right), and the frame information. A slider and buttons scrub through
every frame of every file of the recording.

| Key | Action |
|---|---|
| Left / Right | previous / next frame |
| PageDown / PageUp | 10 frames back / forward |
| Home / End | first / last frame |
| Space | play / pause |
| r | raw (linear) / display-mapped grid |
| n | North-up / head-up |

## Things to know about the data

Details are in [docs/data_format.md](docs/data_format.md). The main points:

- **Bearings are relative to the bow.** `bearing_deg` is a head-up angle. The
  readers rotate with `heading_true` to show North-up (and fall back on COG).
- **The heading is biased** by a few degrees, and the bias differs between
  runs. Use `heading_offset` / `headingOffset` to correct it;
  [docs/dataset_runs.md](docs/dataset_runs.md) lists an estimate per run.
- Timestamps are Unix time in **milliseconds**, UTC.
- Frame groups must be sorted numerically (`frame_10` comes after `frame_9`).
- A missing GPS fix is stored as latitude = longitude = 0; the readers turn it
  into NaN.
- AIS ship names, call signs, IMO numbers and ship types are empty: only position
  reports were logged. MMSI numbers are pseudonymised.

## Citation

If you use the data or this software, please cite the data set on Zenodo:
see [CITATION.cff](CITATION.cff).

## License

The code is released under the MIT license ([LICENSE](LICENSE)). The data set
has its own license, stated on its Zenodo page.

## Acknowledgements

The Navico protocol decoding and the passive capture approach of the logger were
informed by the [radar_pi](https://github.com/opencpn-radar-pi/radar_pi) plugin
for OpenCPN.
