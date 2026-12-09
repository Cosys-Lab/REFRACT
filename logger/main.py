#!/usr/bin/env python3
"""
Navico HALO radar data logger.
Captures radar spokes over Ethernet and NMEA (AIS/GPS/heading) over USB serial.
Logs to HDF5 files in the same format as the radar_pi OpenCPN plugin.

Usage:
    python main.py [options]

See OPERATION.md for full documentation.
"""
import argparse
import json
import logging
import os
import signal
import sys
import threading
import time

from nav_state import NavigationState
from nmea_receiver import NMEAReceiver
from radar_receiver import RadarReceiver
from hdf5_logger import HDF5Logger


def _setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s  %(levelname)-7s  %(name)s  %(message)s',
        datefmt='%H:%M:%S',
    )


def _fix_ownership(run_dir: str, log):
    """Transfer ownership of the run directory to the invoking user (SUDO_USER)."""
    import pwd
    sudo_user = os.environ.get('SUDO_USER', '')
    if not sudo_user:
        return
    try:
        pw = pwd.getpwnam(sudo_user)
        for dirpath, dirnames, filenames in os.walk(run_dir):
            os.chown(dirpath, pw.pw_uid, pw.pw_gid)
            for fname in filenames:
                os.chown(os.path.join(dirpath, fname), pw.pw_uid, pw.pw_gid)
        log.info("Ownership of %s transferred to %s", run_dir, sudo_user)
    except Exception as e:
        log.warning("Could not fix ownership: %s", e)


def _write_summary(run_dir, run_name, run_start, radar, logger, log):
    from datetime import datetime, timezone

    duration_s = time.time() - run_start
    rs = radar.stats
    ls = logger.stats

    spokes_ok = rs['spokes_received'] - rs['spokes_bad_header'] - rs['spokes_bad_status']
    corrupt_total = rs['pkts_short'] + rs['spokes_bad_header'] + rs['spokes_bad_status']

    summary = {
        'run':              run_name,
        'started_utc':      datetime.fromtimestamp(run_start, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'duration_s':       round(duration_s, 1),
        'radar': {
            'pkts_received':     rs['pkts_received'],
            'pkts_short':        rs['pkts_short'],
            'spokes_received':   rs['spokes_received'],
            'spokes_bad_header': rs['spokes_bad_header'],
            'spokes_bad_status': rs['spokes_bad_status'],
            'spokes_ok':         spokes_ok,
            'corrupt_total':     corrupt_total,
            'frames_complete':   rs['frames_complete'],
            'sniffer_restarts':  rs['sniffer_restarts'],
        },
        'hdf5': {
            'files_created':  ls['files_created'],
            'frames_written': ls['frames_written'],
            'write_errors':   ls['write_errors'],
        },
    }

    path = os.path.join(run_dir, 'run_summary.json')
    with open(path, 'w') as f:
        json.dump(summary, f, indent=2)

    log.info("=== Run summary ===")
    log.info("Duration         : %.0f s", duration_s)
    log.info("Packets received : %d  (%d short)", rs['pkts_received'], rs['pkts_short'])
    log.info("Spokes           : %d received  %d ok  %d bad_header  %d bad_status",
             rs['spokes_received'], spokes_ok, rs['spokes_bad_header'], rs['spokes_bad_status'])
    log.info("Corrupt total    : %d", corrupt_total)
    log.info("Frames complete  : %d  (%d written  %d write_errors)",
             rs['frames_complete'], ls['frames_written'], ls['write_errors'])
    log.info("Files created    : %d", ls['files_created'])
    if rs['sniffer_restarts']:
        log.warning("Sniffer restarts : %d", rs['sniffer_restarts'])
    log.info("Summary written  : %s", path)


def main():
    parser = argparse.ArgumentParser(
        description='Navico HALO radar HDF5 logger',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        '--interface', default=None,
        help='Local IP address of the network interface connected to the radar. '
             'Auto-detected if omitted.',
    )
    parser.add_argument(
        '--data-addr', default=None, metavar='IP:PORT',
        help='Skip discovery and subscribe directly to this multicast address, '
             'e.g. 236.6.7.8:6680.  Use tcpdump to find it once, then hardcode.',
    )
    parser.add_argument(
        '--serial', default='/dev/ttyACM0',
        help='Serial port for NMEA input (GPS/AIS/heading)',
    )
    parser.add_argument(
        '--baud', type=int, default=38400,
        help='Serial baud rate',
    )
    parser.add_argument(
        '--output-dir', default=None,
        help='Base directory for radar_logs (default: ~/Desktop/radar_logs). '
             'Each run gets its own dated subfolder automatically.',
    )
    parser.add_argument(
        '--env', default=None, metavar='LABEL',
        help='Environment label appended to the run folder name, '
             'e.g. --env harbor  →  run_003_harbor',
    )
    parser.add_argument(
        '--frames-per-file', type=int, default=50,
        help='Number of radar rotations per HDF5 file before rotating',
    )
    parser.add_argument(
        '--no-nmea', action='store_true',
        help='Disable NMEA receiver (log radar only, no position/AIS)',
    )
    parser.add_argument(
        '--send-wake', action='store_true',
        help='Send 01 B1 wake commands to trigger radar re-announcement. '
             'Only needed if logger starts AFTER the radar. '
             'WARNING: may disrupt a running chartplotter.',
    )
    parser.add_argument(
        '--no-live', action='store_true',
        help='Disable live PPI display',
    )
    parser.add_argument(
        '-v', '--verbose', action='store_true',
        help='Enable debug logging',
    )
    args = parser.parse_args()

    _setup_logging(args.verbose)
    log = logging.getLogger('main')

    from datetime import date
    # Resolve base dir — use real user's home even when run via sudo
    home = os.path.expanduser(f'~{os.environ.get("SUDO_USER", "")}')
    base = args.output_dir or os.path.join(home, 'Desktop', 'radar_logs')
    date_dir = os.path.join(base, date.today().strftime('%Y%m%d'))
    os.makedirs(date_dir, exist_ok=True)

    # Find next run number in today's folder
    existing = [
        d for d in os.listdir(date_dir)
        if os.path.isdir(os.path.join(date_dir, d)) and d.startswith('run_')
    ]
    nums = []
    for d in existing:
        try:
            nums.append(int(d.split('_')[1]))
        except (IndexError, ValueError):
            pass
    run_num = max(nums, default=0) + 1

    # Build run folder name
    label = args.env.strip().lower().replace(' ', '_') if args.env else None
    run_name = f'run_{run_num:03d}' + (f'_{label}' if label else '')
    run_dir  = os.path.join(date_dir, run_name)
    os.makedirs(run_dir, exist_ok=True)
    args.output_dir = run_dir

    run_start = time.time()

    log.info("=== Navico HALO Logger ===")
    log.info("Run              : %s", run_name)
    log.info("Output directory : %s", args.output_dir)
    log.info("Frames per file  : %d", args.frames_per_file)
    if not args.no_nmea:
        log.info("NMEA port        : %s @ %d baud", args.serial, args.baud)

    nav_state = NavigationState()

    live_buf = None
    if not args.no_live:
        from live_view import LiveBuffer, LiveVisualizer
        live_buf = LiveBuffer()

    logger = HDF5Logger(args.output_dir, args.frames_per_file,
                        frame_callback=live_buf.update if live_buf else None)

    threads = []

    # NMEA receiver
    if not args.no_nmea:
        nmea = NMEAReceiver(args.serial, args.baud, nav_state)
        nmea.start()
        threads.append(nmea)

    # Radar receiver
    radar = RadarReceiver(args.interface, nav_state, logger,
                          send_wake=args.send_wake,
                          data_addr=args.data_addr)
    radar.start()
    threads.append(radar)

    def _shutdown(*_):
        log.info("Shutting down …")
        for t in threads:
            if hasattr(t, 'stop'):
                t.stop()

    signal.signal(signal.SIGINT,  _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    if live_buf:
        # Live view runs on main thread; closing the window shuts everything down
        log.info("Logger running — close the window or press Ctrl-C to stop")
        LiveVisualizer(live_buf, on_close=_shutdown,
                       radar=radar, logger=logger).run()
    else:
        stop_requested = threading.Event()
        def _shutdown_and_stop(*_):
            _shutdown()
            stop_requested.set()
        signal.signal(signal.SIGINT,  _shutdown_and_stop)
        signal.signal(signal.SIGTERM, _shutdown_and_stop)
        log.info("Logger running — press Ctrl-C to stop")
        stop_requested.wait()

    for t in threads:
        t.join(timeout=3)

    _write_summary(run_dir, run_name, run_start, radar, logger, log)
    _fix_ownership(run_dir, log)

    log.info("Done.")


if __name__ == '__main__':
    main()
