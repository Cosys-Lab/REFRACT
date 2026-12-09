# Navico HALO Radar Logger — Operation Manual

Standalone Python application that passively captures Navico HALO 20 radar spoke data
over Ethernet and navigation data (GPS, AIS, heading) over USB serial, and logs
everything to HDF5 files with an optional live PPI display.
Runs alongside the MFD/chartplotter without interfering with it.

---

## Hardware setup

```
[ HALO 20 antenna ]
        │  Ethernet
        ▼
[ Network switch ]
        │  Ethernet
        ├──────────────────── [ MFD / chartplotter ]   (169.254.202.2)
        └──────────────────── [ Linux PC ]              (169.254.236.121)
                                    │  USB serial
                                    ▼
                             [ NMEA 0183 mux / GPS / AIS receiver ]
```

The PC and the radar must be on the same Ethernet segment.
WiFi interfaces are automatically ignored.

---

## First-time network setup

Run once after installing (and again after each reboot until made persistent):

```bash
sudo bash logger/setup_network.sh
```

This adds the multicast route, opens the UFW firewall on the radar interface,
persists the route in `/etc/rc.local`, and adds a sudoers rule so the logger
can run without typing a password. See `NETWORK_SETUP.md` for full details.

---

## Running

```bash
cd logger
./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121
```

`run.sh` selects the correct venv Python and adds `sudo` (needed for
`CAP_NET_RAW` packet capture). The sudoers rule installed by `setup_network.sh`
means no password is prompted.

### All options

| Flag | Default | Description |
|------|---------|-------------|
| `--data-addr IP:PORT` | — | **Required.** Radar spoke data multicast address. Use `236.6.7.8:6678` for this setup. Bypasses discovery entirely. |
| `--interface IP` | auto | Local IP of the Ethernet interface connected to the radar (`169.254.236.121`) |
| `--serial PORT` | `/dev/ttyACM0` | Serial port for NMEA input |
| `--baud N` | `38400` | Serial baud rate |
| `--output-dir PATH` | `~/Desktop/radar_logs/YYYYMMDD` | Where to write HDF5 files |
| `--frames-per-file N` | `50` | Radar rotations per HDF5 file |
| `--no-nmea` | off | Disable serial input (radar only) |
| `--no-live` | off | Disable live PPI window |
| `--send-wake` | off | Send 01 B1 wake command to trigger radar re-announcement. Only needed if no `--data-addr` and logger starts after radar. **May briefly disrupt MFD.** |
| `-v` | off | Verbose / debug logging |

### Examples

```bash
# Standard run with live display, labeled
./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121 --env harbor

# Headless, no label
./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121 --no-live

# Radar only, no GPS/AIS
./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121 --no-nmea --no-live

# Custom base directory (run folders still created inside)
./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121 --output-dir /data/radar
```

---

## Output files

```
~/Desktop/radar_logs/
└── 20260502/
    ├── run_001_harbor/
    │   ├── radar_log_091500.h5
    │   └── radar_log_092130.h5
    ├── run_002/
    │   └── radar_log_100000.h5
    └── run_003_open_sea/
        └── radar_log_143000.h5
```

Each launch of the logger creates a new `run_NNN` subfolder under today's date.
Use `--env LABEL` to append a description (spaces become underscores).
A new HDF5 file is started every 50 frames. Each frame = one full radar rotation (~2.5 s).

### HDF5 schema

The file format is documented in full in [`../docs/data_format.md`](../docs/data_format.md).
In short: one group `/frame_NNNNN` per rotation, with subgroups `radar_data`
(polar grids `[2048 x 1024]` uint8, bearings, ranges, Unix-ms timestamp),
`platform` (GPS position, heading, COG, speed), `radar_config` and `ais_targets`.

### Reading with Python

```python
import refract                      # pip install -e python/   (from the repo root)

data = refract.load_file('radar_log_20260502_120000.h5')
frame = data['frames'][0]
grid = frame['radar_data']['polar_grid_raw']   # [2048, 1024] uint8
lat = frame['platform']['latitude']
```

Use the `refract` viewer from this repository (see `python/`) for a quick graphical check:
```bash
refract-view ~/Desktop/radar_logs/20260502/run_001
```

---

## NMEA input

| Sentence | Used for |
|----------|---------|
| `$GPGGA` | Latitude, longitude |
| `$GPRMC` | Lat, lon, COG, SOG |
| `$GPVTG` | COG, SOG |
| `$HCHDT` | True heading |
| `!AIVDM` | AIS Class A/B targets |

Default baud rate: **38400**. Change with `--baud 4800` for older GPS units.

---

## Installation

```bash
cd logger
pip install -r requirements.txt   # includes scapy
sudo bash setup_network.sh
```

### Dependencies

| Package    | Purpose |
|------------|---------|
| `h5py`     | HDF5 file writing |
| `numpy`    | Spoke array operations |
| `pyserial` | USB serial port |
| `pynmea2`  | NMEA 0183 parsing |
| `pyais`    | AIS payload decoding |
| `matplotlib` | Live PPI display |
| `scapy`    | Passive packet capture (no IGMP, no MFD disruption) |

---

## Troubleshooting

**No spoke data received**
- Run `sudo bash setup_network.sh` — the multicast route may be missing after reboot.
- Confirm the radar is transmitting (green light on antenna, radar active on MFD).
- Check with tcpdump: `sudo tcpdump -i enx6c1ff76aeb28 -n udp` — you should see
  packets from `169.254.236.64` to `236.6.7.8`.

**MFD loses radar data when logger is running**
- This should NOT happen with the current implementation (passive scapy sniff).
- If it does, check that you are NOT passing `--send-wake` repeatedly.

**`scapy.error.Scapy_Exception: Not running`**
- Harmless — occurs only on shutdown. Fixed in current code.

**No NMEA data**
- Check port: `ls /dev/ttyACM*`
- Test manually: `screen /dev/ttyACM0 38400`
- Try `--baud 4800` for older devices.

**Files saved to wrong location / `/root/Desktop`**
- Caused by running as root. `run.sh` uses `SUDO_USER` to resolve the correct
  home directory automatically. Make sure you use `./run.sh` and not `sudo python`.

---

## File structure

```
logger/
├── main.py             Entry point, argument parsing, thread wiring
├── radar_receiver.py   Navico protocol, scapy sniffing, spoke assembly
├── hdf5_logger.py      HDF5 writer, 50-frames-per-file rotation
├── nmea_receiver.py    Serial NMEA parser (GPS, AIS, heading)
├── nav_state.py        Thread-safe navigation state (AIS targets expire after 10 min)
├── live_view.py        Matplotlib live PPI (FuncAnimation on main thread)
├── setup.sh            One-time setup (venv, dependencies, network)
├── run.sh              Launch wrapper (venv python + sudo)
├── run_default_logger.sh  Launch with the fixed HALO 20 settings
├── setup_network.sh    One-time network setup
├── test_recv.py        Minimal socket test
├── requirements.txt    Python dependencies
├── NETWORK_SETUP.md    Network setup details and rationale
└── OPERATION.md        This file
```
