# REFRACT data format

This document describes the HDF5 files of the REFRACT marine radar data set and
the conventions that the Python and MATLAB readers in this repository follow.

## 1. Recording and folder layout

The data were recorded with a Navico HALO 20 X-band radar on a vessel sailing in
the Oosterschelde, along the Zeeland coast and offshore in the North Sea
(51.42–51.93° N, 3.25–3.94° E), between May and July 2026. A passive logger (in
`logger/`) captured the radar spoke stream from the ship's Ethernet network,
together with the NMEA 0183 stream (GPS, heading, AIS) from a USB serial port.

```
Data/
  20260502/                      day folder (early recordings: files directly in the day folder)
    radar_log_20260502_073254.h5
    ...
  20260703/
    run_001_goes_to_roompot/     one folder per run, with a short description
      radar_log_20260703_074354.h5
      ...
      run_summary.json           logger statistics (packets, spokes, frames, errors)
```

- One file holds up to 50 frames; one frame is one antenna rotation (about 1.9 s,
  2.5 s in some segments).
- File names carry the UTC time of the first frame: `radar_log_YYYYMMDD_HHMMSS.h5`.
  Sorting by name is chronological.
- A run is the set of files in one folder. Frames follow each other without gaps,
  except for one gap of 145 s in the May recording.

## 2. Frame groups

Each file contains groups `/frame_N`. Recordings from June onward use zero-padded
names (`frame_00000` ... `frame_00049`); the May recording uses `frame_0`,
`frame_1`, ... without padding. **Always sort frames by the integer**, not by
name: as strings, `frame_10` sorts before `frame_2`. Both readers do this.

The first frame index in a file is not always 0 (some files start at `frame_1` or
`frame_00002`), so use the sorted group list rather than assuming names.

## 3. Datasets per frame

All paths are relative to `/frame_N/`. Arrays are shown in HDF5 (C) order, as
Python reads them. MATLAB's `h5read` returns them transposed; the MATLAB reader
transposes them back so the shapes are the same in both languages.

### `radar_data/`

| Dataset | Type | Shape | Description |
|---|---|---|---|
| `polar_grid` | uint8 | [2048, 1024] | Echo intensity per spoke and range bin, display-mapped levels (0, 50, 64, ..., 244) |
| `polar_grid_raw` | uint8 | [2048, 1024] | Same echoes, linear: the radar's 4-bit sample times 17 (0, 17, ..., 255) |
| `bearing_deg` | float32 | [2048] | Spoke angle **relative to the bow**, clockwise [deg], ascending, spacing 360/2048 |
| `range_meters` | float32 | [1024] | Range of each bin [m], `linspace(0, range_setting, 1024)` |
| `timestamp` | int64 | scalar | Time of the completed rotation, Unix time in **milliseconds** (UTC) |
| `timestamp_str` | string | scalar | Same time as text, `YYYY-MM-DD HH:MM:SS` (UTC) |

The radar delivers 4-bit samples, so both grids take 16 distinct values.
`polar_grid_raw` is the one to use for processing; `polar_grid` reproduces the
contrast of the chart plotter display.

In the May recording the spoke angles start at 0°; from June onward they are
offset by half a spoke (0.088°, 0.264°, ...).

### `platform/` (own ship, from NMEA)

| Dataset | Type | Description |
|---|---|---|
| `latitude`, `longitude` | float64 | WGS84 position [deg] |
| `heading_true` | float64 | Heading from the ship's heading sensor [deg] |
| `cog` | float64 | Course over ground from GPS [deg] |
| `speed_knots`, `speed_ms`, `speed_kmh` | float64 | Speed over ground in kn, m/s, km/h |

The logger writes **0** when a value is not available. For the position the
readers replace `latitude = longitude = 0` by NaN (that position does not occur
in the data set). A heading or course of 0 cannot be told apart from North and is
left as stored.

### `radar_config/`

| Dataset | Type | Description |
|---|---|---|
| `range_meters` | int32 | Range setting [m]; equals the last value of `radar_data/range_meters` |
| `spokes`, `spoke_len_max` | int32 | 2048 and 1024 |
| `pixels_per_meter` | float64 | `1024 / range_meters` |
| `rotation_period_ms` | int32 | Measured time of the rotation [ms]; the first frame of a run can hold a meaningless value |
| `radar_name`, `radar_type` | string | `Navico Halo A` |
| `radar_ip` | string | Multicast address of the spoke stream |
| `radar_serial` | string | `N/A` (not captured) |
| `radar_id` | int32 | Always 0 |
| `gain`, `sea_clutter`, `rain_clutter`, `doppler_mode`, `doppler_threshold`, `doppler_count` | int32 | Always 0: the passive logger cannot see the radar's control settings |

Range settings in the data set run from 86 m to 86.75 km.

### `ais_targets/` (ships around, from AIS)

| Dataset | Type | Description |
|---|---|---|
| `count` | int32 | Number of targets N (0 when none; then the other datasets are absent) |
| `mmsi` | int32 [N] | Ship identifier, replaced by a consistent pseudonym in the published data |
| `class` | int32 [N] | 0 = class A, 1 = class B |
| `nav_status` | int32 [N] | AIS navigational status |
| `lat`, `lon` | float64 [N] | Last reported position [deg] |
| `sog`, `cog`, `hdg` | float64 [N] | Speed [kn], course and heading [deg] as reported; `hdg = 511` and `cog = 360` mean not available |
| `rot` | int32 [N] | Rate of turn field as reported in the AIS message (not converted to deg/min) |
| `range_nm`, `bearing` | float64 [N] | Range [NM] and true bearing [deg] from own ship, computed from the two positions |
| `ship_type`, `imo` | int32 [N] | Always 0 (static AIS messages were not logged) |
| `callsign`, `ship_name` | string [N] | Empty for the same reason |
| `cpa_valid`, `cpa`, `tcpa`, `alarm_state` | | Not computed (0 or NaN) |

A target stays in the list for 10 minutes after its last report, so the listed
position can be older than the radar frame.

## 4. Bearings and orientation

The radar reports spoke angles relative to the bow: the stored `bearing_deg` is a
**head-up** angle. To show or process the data North-up, add the heading:

    true bearing = bearing_deg + heading_true

The readers and viewers do this by default (`north_up=True` in Python,
`doNorthUp = 1` in MATLAB), and fall back on `cog` when the heading is missing.

**Heading bias.** Matching radar echoes with AIS positions shows that
`heading_true` is biased, and that the bias differs between runs: the best
correction lies between −24.5° and +5.5°, for most runs between −5° and −17°.
Rotating with the course over ground instead (frames above 4 kn) aligns the
echoes within 1.5° for the runs up to 24 July (run 001); for the later runs the
COG-based offset is also a few degrees (−3° to −14°), so part of the error may
come from the radar's own bearing alignment. The estimates per run are in
[dataset_runs.md](dataset_runs.md).

Pass a `heading_offset` (Python) or `headingOffset` (MATLAB) in degrees to
correct the heading; the offset is added to `heading_true`. The estimates are
made from a sample of 40 frames per run and are meant as a starting point, not
as a calibration.

## 5. Conventions shared by the Python and MATLAB readers

| | Python (`refract`) | MATLAB (`+refract`) |
|---|---|---|
| Field names | as in HDF5: `radar_data['polar_grid_raw']` | camelCase: `radarData.polarGridRaw` |
| AIS group | `frame['ais']` | `frame.ais` |
| Frame index | 0-based | 1-based |
| Grid shape | [spokes, bins] | [spokes x bins] |
| Strings | `str`, list of `str` | `string`, string array |
| Time | `timestamp` (int, ms) and `time_utc` (`datetime`, UTC) | `timestamp` (int64, ms) and `timeUtc` (`datetime`, UTC) |

PPI scan conversion is identical in both (checked by the tests against
`sample_data/reference/ppi_reference.h5`):

- Displayed angle 0° is up, clockwise positive; x = r sin(angle), y = r cos(angle).
- Image row 1 is the top edge; pixel centres are `linspace(-R, R, size)`, with R
  the last range bin.
- Bilinear interpolation in (bearing, range), periodic in bearing; pixels beyond
  R are 0.
- A rotation (North-up) is a circular shift of the spokes by
  `floor(rotation / (360/2048) + 0.5)` rows, applied before interpolation.
