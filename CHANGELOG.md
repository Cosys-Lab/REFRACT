# Changelog

## 1.0.0 (2026-12-09)

First public version.

- Python package `refract` and MATLAB package `+refract` with the same functions:
  readers for files, frames and whole recordings, PPI scan conversion,
  North-up/head-up rotation, PPI and B-scope plots, interactive viewer, video export.
- File format documentation (`docs/data_format.md`) and per-run statistics
  (`docs/dataset_runs.md`).
- Sample data and a cross-language reference for the tests.
- The logger that recorded the data (`logger/`), copied from the internal
  REFRACT data logging repository at commit 6818896 (with the working-tree
  change that drops AIS static-data messages).
