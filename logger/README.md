# REFRACT logger

The software that recorded the REFRACT data set. It runs on Linux next to the
ship's chart plotter, captures the Navico HALO 20 spoke stream passively from
the Ethernet network (no multicast join, so the radar and plotter are not
disturbed), reads GPS, heading and AIS from an NMEA 0183 serial port, and writes
one HDF5 group per antenna rotation.

It is included for reference: it documents how the data were produced. You do
not need it to read or view the data; use the `python/` or `matlab/` packages.

- [OPERATION.md](OPERATION.md): setup, running, output files, troubleshooting
- [NETWORK_SETUP.md](NETWORK_SETUP.md): network configuration and why it is needed
- [../docs/data_format.md](../docs/data_format.md): the file format

Copied from the internal REFRACT data logging repository at commit `6818896`.
The shell scripts (`setup.sh`, `run.sh`, `run_default_logger.sh`,
`setup_network.sh`) are for the Linux logging PC only.
