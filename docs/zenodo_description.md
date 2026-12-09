# REFRACT marine radar data set: Zenodo description (draft)

Text for the Description field of the data set record on Zenodo. Items in
[brackets] still need to be filled in.

---

This dataset contains marine radar recordings made on board a vessel sailing in the Oosterschelde, along the Zeeland coast and offshore in the North Sea (51.42–51.93° N, 3.25–3.94° E). The radar was a Navico HALO 20 X-band radar. Every radar frame is stored together with the vessel's own GPS position, heading and speed, and with the AIS reports of the ships around it. This makes the dataset suitable for work such as radar-based vessel detection, tracking, radar–AIS association, clutter and coastline studies, and machine learning on raw radar data.

**Contents**

The recordings were made between May and July 2026. They consist of 13 runs (40.6 hours, about 560 km sailed) and 67,066 radar frames in 1,348 HDF5 files (12 GB). A run is one continuous recording, from 20 minutes to almost 9 hours long, and covers harbour, estuary, coastal and offshore conditions. The radar range setting was changed during the runs and goes from 86 m to 86.75 km. Up to 42 AIS targets are present per frame, 12 on average.

| Run | Date | Duration | Frames | Area |
|---|---|---|---|---|
| 20260502 | 2 May | 1.1 h | 2,066 | Zeeland |
| 20260627 | 27 June | 2.4 h | 4,488 | Zeeland |
| run_001_goes_to_roompot | 3 July | 2.7 h | 5,006 | Roompot |
| run_001_rp_to_colijn | 4 July | 2.6 h | 4,626 | Zeeland |
| run_002_gs_to_rp | 4 July | 1.2 h | 2,292 | Zeeland |
| run_001_offshore_1 | 8 July | 8.7 h | 13,375 | North Sea, offshore |
| run_001_oosterschelde | 15 July | 4.5 h | 8,209 | Oosterschelde |
| run_001_offshore_2 | 24 July | 4.4 h | 6,944 | North Sea, offshore |
| run_002_short_coastal | 24 July | 0.3 h | 576 | Coastal |
| run_003_short_coastal_2 | 24 July | 0.4 h | 683 | Coastal |
| run_001_to_cadzand | 28 July | 3.2 h | 5,536 | Towards Cadzand |
| run_002_to_banjaard | 28 July | 2.6 h | 3,809 | Towards the Banjaard |
| run_001_long_trip | 29 July | 6.5 h | 9,456 | Zeeland |

refract_dataset_overview.pdf gives maps and statistics for each run.

**Data format**

The data are organised in one folder per recording day, with one subfolder per run from July onward. Each HDF5 file holds up to 50 frames, and each frame is one full antenna rotation (about 1.9 s). A frame contains:

- the radar echoes as a polar grid of 2048 spokes × 1024 range bins (8-bit, 16 intensity levels), both linear and as the chart plotter displays them, with the angle of each spoke and the range of each bin;
- the time of the rotation (UTC, millisecond resolution);
- the vessel's position, heading, course and speed over ground;
- the radar's range setting and measured rotation period;
- the AIS targets received in the preceding 10 minutes: position, speed, course, heading, navigational status, and their range and bearing from the vessel.

Vessel identifiers (MMSI) have been replaced by consistent pseudonyms. Ship names, call signs, IMO numbers and ship types were not recorded.

**Things to know before using the data**

- The spoke angles are relative to the bow (head-up). Add the vessel heading to obtain true bearings.
- The heading sensor has a bias of a few degrees that differs between runs. Estimates per run, from matching radar echoes with AIS positions, are given in the software repository.
- The radar was recorded passively from the ship's network. Gain, sea and rain clutter settings could not be captured and are stored as 0.
- A missing GPS fix is stored as 0.

**Software**

Python and MATLAB packages to read the files, convert frames to Cartesian (PPI) images, and browse a run in an interactive viewer are available at https://github.com/Cosys-Lab/REFRACT [and archived on Zenodo: DOI]. The repository also documents the file format in full and contains the logging software that recorded the data.

**Acknowledgements**

[Funding, vessel and crew, people involved.]
