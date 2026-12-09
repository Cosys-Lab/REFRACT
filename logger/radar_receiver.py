"""
Navico HALO radar receiver.

Discovery flow:
  1. Listen on multicast 236.6.7.5:6878 for the 01 B2 announcement.
  2. Parse RadarReport_01B2 to extract addrDataA (dynamic multicast address).
  3. Subscribe to that address and receive spoke packets.
  4. Assemble complete rotations and hand them to HDF5Logger.
"""
import socket
import struct
import threading
import time
import logging
import ipaddress

import numpy as np

from nav_state import NavigationState
from hdf5_logger import HDF5Logger, SPOKES, SPOKE_LEN

log = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────
NAVICO_COMMON_MCAST = '236.6.7.5'
NAVICO_COMMON_PORT  = 6878

FRAME_HDR_LEN  = 8     # radar_frame_pkt.frame_hdr
SPOKE_HDR_LEN  = 24    # br4g_header
SPOKE_DATA_LEN = 512   # 1024 samples, 4-bit packed
RADAR_LINE_LEN = SPOKE_HDR_LEN + SPOKE_DATA_LEN    # 536 bytes

NAVICO_SPOKES_RAW = 4096   # angle units per full rotation
WRAP_THRESHOLD    = 1000   # angle units below which we consider a wrap

# Lookup table: low nibble and high nibble of each byte → 8-bit intensity
# From NavicoReceive.h lookupNibbleToByte
_NIBBLE = np.array([0x00, 0x32, 0x40, 0x4e, 0x5c, 0x6a, 0x78, 0x86,
                    0x94, 0xa2, 0xb0, 0xbe, 0xcc, 0xda, 0xe8, 0xf4],
                   dtype=np.uint8)

# Pre-build full 256-entry tables (indexed by raw byte)
_LOOKUP_LOW  = np.array([_NIBBLE[i & 0x0f]         for i in range(256)], dtype=np.uint8)
_LOOKUP_HIGH = np.array([_NIBBLE[(i >> 4) & 0x0f]  for i in range(256)], dtype=np.uint8)


def _unpack_spokes(raw: bytes) -> np.ndarray:
    """Expand 512 packed nibble bytes → 1024 uint8 samples."""
    b = np.frombuffer(raw, dtype=np.uint8)
    out = np.empty(SPOKE_LEN, dtype=np.uint8)
    out[0::2] = _LOOKUP_LOW[b]
    out[1::2] = _LOOKUP_HIGH[b]
    return out


def _unpack_spokes_raw(raw: bytes) -> np.ndarray:
    """Linear expansion: nibble × 17, no display mapping."""
    b = np.frombuffer(raw, dtype=np.uint8)
    out = np.empty(SPOKE_LEN, dtype=np.uint8)
    out[0::2] = (b & 0x0f) * 17
    out[1::2] = ((b >> 4) & 0x0f) * 17
    return out


def _halo_range_meters(large: int, small: int) -> float:
    """HALO range formula from NavicoReceive.cpp."""
    if large == 0x80:
        return 0.0 if small == 0xffff else small / 4.0
    return large * small / 512.0


def _is_wireless(iface_name: str) -> bool:
    """Return True if the interface is a WiFi adapter."""
    import os
    return os.path.exists(f'/sys/class/net/{iface_name}/wireless')


def _list_interfaces() -> list[str]:
    """Return IPv4 addresses of wired (non-loopback, non-WiFi) interfaces."""
    import subprocess
    ips = []
    try:
        out = subprocess.check_output(['ip', '-4', 'addr', 'show'],
                                      text=True, stderr=subprocess.DEVNULL)
        current_iface = None
        for line in out.splitlines():
            stripped = line.strip()
            if not line.startswith(' '):
                # Interface line: "2: eth0: <FLAGS> ..."
                current_iface = stripped.split(':')[1].strip().split('@')[0]
            elif stripped.startswith('inet ') and current_iface:
                ip = stripped.split()[1].split('/')[0]
                if ip.startswith('127.'):
                    continue
                if _is_wireless(current_iface):
                    log.debug("Skipping wireless interface %s (%s)", current_iface, ip)
                    continue
                ips.append(ip)
    except Exception:
        pass
    return ips


def _join_mcast(sock: socket.socket, group: str, iface_ip: str):
    mreq = socket.inet_aton(group) + socket.inet_aton(iface_ip)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)


def _udp_mcast_socket(group: str, port: int, iface_ip: str) -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    except AttributeError:
        pass
    # Large buffer for 17 kB fragmented spoke packets
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
    s.bind(('', port))
    _join_mcast(s, group, iface_ip)
    s.settimeout(2.0)
    return s


def _iface_name_from_ip(ip: str) -> str:
    """Return the interface name that has the given IPv4 address."""
    import subprocess
    try:
        out = subprocess.check_output(['ip', '-4', 'addr', 'show'],
                                      text=True, stderr=subprocess.DEVNULL)
        current_iface = None
        for line in out.splitlines():
            if not line.startswith(' '):
                current_iface = line.split(':')[1].strip().split('@')[0]
            elif 'inet ' in line and current_iface:
                if line.split()[1].split('/')[0] == ip:
                    return current_iface
    except Exception:
        pass
    return ip   # fallback: hope scapy accepts the IP string


def _local_iface_ip(preferred: str | None) -> str:
    """Return a usable local IP on a multicast-capable interface."""
    if preferred:
        return preferred
    # Try to find an interface that can reach the radar multicast range
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('236.6.7.5', 1))
            return s.getsockname()[0]
    except Exception:
        return '0.0.0.0'


# ── RadarReport_01B2 parser ────────────────────────────────────────────────
# struct layout (little-endian, packed):
#   uint16 id          [0:2]
#   char   serialno[16][2:18]
#   packed addr0       [18:24]  (6 bytes: 4 IP + 2 port, network order)
#   uint8  u1[12]      [24:36]
#   packed addr1       [36:42]
#   uint8  u2[4]       [42:46]
#   packed addr2       [46:52]
#   uint8  u3[10]      [52:62]
#   packed addr3       [62:68]
#   uint8  u4[4]       [68:72]
#   packed addr4       [72:78]
#   uint8  u5[10]      [78:88]
#   packed addrDataA   [88:94]   ← we need this
#   uint8  u6[4]       [94:98]
#   packed addrSendA   [98:104]
#   uint8  u7[4]       [104:108]
#   packed addrReportA [108:114]
#   ...

def _send_wake(sock: socket.socket, iface_ip: str):
    """
    Send the 2-byte wake command [0x01, 0xB1] to 236.6.7.5:6878.
    The radar responds by re-broadcasting its 01 B2 address announcement.
    Same mechanism as NavicoLocate::WakeRadar() in radar_pi.
    """
    WAKE_COMMAND = bytes([0x01, 0xB1])
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((iface_ip, 0))
        s.sendto(WAKE_COMMAND, (NAVICO_COMMON_MCAST, NAVICO_COMMON_PORT))
        s.close()
        log.debug("Sent wake command from %s", iface_ip)
    except Exception as e:
        log.debug("Wake send failed on %s: %s", iface_ip, e)


def _parse_packed_addr(data: bytes, offset: int) -> tuple[str, int]:
    """Parse a PackedAddress at offset → (ip_str, port_host_order)."""
    ip_bytes = data[offset:offset + 4]
    port_net, = struct.unpack_from('!H', data, offset + 4)
    return socket.inet_ntoa(ip_bytes), port_net


def _parse_01b2(data: bytes) -> dict | None:
    """
    Parse RadarReport_01B2.
    Returns a dict with 'radars' list — one entry per available radar (A, B).
    Offsets from NavicoLocate.cpp struct:
      addrDataA [88], addrSendA [98], addrReportA [108]
      addrDataB [124], addrSendB [134], addrReportB [144]
    B radar present if packet length > 150.
    """
    if len(data) < 114:
        return None
    if data[0] != 0x01 or data[1] != 0xB2:
        return None
    serial = data[2:18].rstrip(b'\x00').decode('ascii', errors='replace')

    data_ip, data_port = _parse_packed_addr(data, 88)
    return {
        'serial': serial,
        'radars': [{
            'index':       0,
            'name':        'Navico Halo',
            'serial':      serial,
            'data_ip':     data_ip,
            'data_port':   data_port,
            'report_ip':   _parse_packed_addr(data, 108)[0],
            'report_port': _parse_packed_addr(data, 108)[1],
        }],
    }


# ── Frame assembler ────────────────────────────────────────────────────────
class FrameAssembler:
    """Collects spokes into complete rotations."""

    def __init__(self):
        self._grid     = np.zeros((SPOKES, SPOKE_LEN), dtype=np.uint8)
        self._grid_raw = np.zeros((SPOKES, SPOKE_LEN), dtype=np.uint8)
        self._bearings = np.zeros(SPOKES, dtype=np.float32)
        self._prev_angle: int | None = None
        self._range_m:    float = 0.0
        self._ts_ms:      int   = 0
        self._rot_start:  float = 0.0   # time.monotonic() of rotation start
        self._rot_period: int   = 2500  # ms, default ~24 RPM

    def feed_spoke(self, angle_raw: int, spoke_data: bytes,
                   large_range: int, small_range: int,
                   ts_ms: int) -> np.ndarray | None:
        """
        Add one spoke.  Returns (grid, grid_raw, bearings, range_m, ts_ms, rot_period_ms)
        tuple when a full rotation is complete, otherwise None.
        """
        # Detect rotation wrap-around
        wrapped = False
        if self._prev_angle is not None:
            if angle_raw < self._prev_angle and (self._prev_angle - angle_raw) > WRAP_THRESHOLD:
                wrapped = True

        if wrapped:
            # Save completed frame before resetting
            result = (
                self._grid.copy(),
                self._grid_raw.copy(),
                self._bearings.copy(),
                self._range_m,
                self._ts_ms,
                self._rot_period,
            )
            now = time.monotonic()
            self._rot_period = max(500, int((now - self._rot_start) * 1000))
            self._rot_start = now
            self._grid[:]     = 0
            self._grid_raw[:] = 0
            self._bearings[:] = 0.0
        else:
            result = None

        spoke_idx = (angle_raw // 2) % SPOKES
        self._grid[spoke_idx]     = _unpack_spokes(spoke_data)
        self._grid_raw[spoke_idx] = _unpack_spokes_raw(spoke_data)
        self._bearings[spoke_idx] = angle_raw * 360.0 / NAVICO_SPOKES_RAW
        self._range_m = _halo_range_meters(large_range, small_range)
        self._ts_ms   = ts_ms
        self._prev_angle = angle_raw
        return result


# ── Main receiver thread ───────────────────────────────────────────────────
class RadarReceiver(threading.Thread):
    def __init__(self, iface_ip: str | None,
                 nav_state: NavigationState,
                 logger: HDF5Logger,
                 send_wake: bool = False,
                 data_addr: str | None = None):
        super().__init__(daemon=True, name='RadarReceiver')
        self._iface      = _local_iface_ip(iface_ip)
        self._nav        = nav_state
        self._logger     = logger
        self._send_wake  = send_wake
        self._stop_event = threading.Event()
        self._radar_info: dict | None = None
        self._static_data_addr = data_addr   # "IP:PORT" bypasses discovery
        self._stats = {
            'pkts_received':     0,
            'pkts_short':        0,
            'spokes_received':   0,
            'spokes_bad_header': 0,
            'spokes_bad_status': 0,
            'frames_complete':   0,
            'sniffer_restarts':  0,
        }

    @property
    def stats(self) -> dict:
        return dict(self._stats)

    def stop(self):
        self._stop_event.set()

    def run(self):
        ifaces = _list_interfaces()
        log.info("Available interfaces: %s", ifaces)
        log.info("Using interface: %s", self._iface)
        if self._iface == '0.0.0.0' or self._iface not in ifaces:
            log.warning("Interface %s may be wrong. Available: %s",
                        self._iface, ifaces)
            log.warning("Use --interface <ip> to specify the correct one.")

        if self._static_data_addr:
            self._setup_static(self._static_data_addr)
        else:
            self._discover()

        if self._radar_info:
            self._receive_data()
        else:
            log.error("Discovery failed. No HALO radar found.")
            log.error("Check: radar is on, same Ethernet segment, correct --interface")
            log.error("Tip: use --data-addr IP:PORT to skip discovery entirely.")

    def _setup_static(self, addr: str):
        """Build radar_info from a hardcoded IP:PORT string."""
        try:
            ip, port_str = addr.rsplit(':', 1)
            port = int(port_str)
        except ValueError:
            log.error("Invalid --data-addr format '%s', expected IP:PORT", addr)
            return
        log.info("Skipping discovery — using static data address %s:%d", ip, port)
        self._radar_info = {
            'serial': 'N/A',
            'radars': [{
                'index':       0,
                'name':        'Navico Halo A',
                'serial':      'N/A',
                'data_ip':     ip,
                'data_port':   port,
                'report_ip':   '0.0.0.0',
                'report_port': 0,
            }],
        }

    # ── Discovery ──────────────────────────────────────────────────────────
    def _discover(self):
        """
        Open a discovery socket on every available interface simultaneously.
        The HALO only broadcasts 01 B2 when it starts transmitting, so we
        must be listening on the right interface before that happens.
        """
        import select

        ifaces = _list_interfaces() or [self._iface]
        log.info("Opening discovery sockets on all interfaces: %s", ifaces)

        sockets = []
        for ip in ifaces:
            try:
                s = _udp_mcast_socket(NAVICO_COMMON_MCAST,
                                      NAVICO_COMMON_PORT, ip)
                sockets.append((s, ip))
                log.info("  Listening on %s  (%s:%d)",
                         ip, NAVICO_COMMON_MCAST, NAVICO_COMMON_PORT)
            except Exception as e:
                log.warning("  Could not join multicast on %s: %s", ip, e)

        if not sockets:
            log.error("No discovery sockets could be opened.")
            return

        pkt_count = 0
        last_wake = -999.0   # force immediate send on first iteration
        try:
            while not self._stop_event.is_set():
                # Periodically send wake during discovery only.
                # The loop exits the moment 01 B2 is received, so wakes
                # stop as soon as the radar has announced itself.
                if self._send_wake and (time.monotonic() - last_wake >= 5.0):
                    for s, ip in sockets:
                        _send_wake(s, ip)
                    last_wake = time.monotonic()

                fds = [s for s, _ in sockets]
                readable, _, _ = select.select(fds, [], [], 2.0)

                if not readable:
                    continue

                for sock in readable:
                    data, addr = sock.recvfrom(512)
                    pkt_count += 1
                    log.debug("Discovery pkt #%d from %s  len=%d  hdr=%s",
                              pkt_count, addr, len(data), data[:4].hex())

                    info = _parse_01b2(data)
                    if info:
                        iface_ip = next(ip for s2, ip in sockets if s2 is sock)
                        for r in info['radars']:
                            log.info("Found %s on interface %s: data=%s:%d",
                                     r['name'], iface_ip,
                                     r['data_ip'], r['data_port'])
                        self._iface = iface_ip
                        self._radar_info = info
                        return
                    else:
                        log.debug("Unrecognised packet type %s from %s",
                                  data[:2].hex(), addr)
        finally:
            for s, _ in sockets:
                s.close()

    # ── Data reception ─────────────────────────────────────────────────────
    def _receive_data(self):
        """
        Passive packet capture via scapy (AF_PACKET / libpcap).
        No IGMP join is sent, so the radar never learns about this subscriber
        and the MFD / chartplotter continues to work undisturbed.
        Requires: pip install scapy  and  CAP_NET_RAW (run with sudo or setcap).
        """
        try:
            from scapy.all import AsyncSniffer, IP, UDP, IPSession, conf as scapy_conf
            scapy_conf.verb = 0
        except ImportError:
            log.error("scapy not found — install with: pip install scapy")
            log.error("Falling back to multicast socket (may disrupt MFD).")
            self._receive_data_mcast()
            return

        radars  = self._radar_info['radars']
        ports   = {r['data_port']: (r, FrameAssembler()) for r in radars}
        iface   = _iface_name_from_ip(self._iface)
        pkt_counts = {p: 0 for p in ports}
        last_warn  = [time.monotonic()]

        # BPF filter: capture all packets to the radar data addresses.
        # Must include raw IP fragments (which have no UDP header) so that
        # IPSession can reassemble the ~12-fragment 17 kB spoke datagrams.
        hosts = ' or '.join(f'dst host {r["data_ip"]}' for r in radars)
        bpf = f'({hosts})'

        def _on_packet(pkt):
            if self._stop_event.is_set():
                return
            try:
                if IP not in pkt or UDP not in pkt:
                    return
                dport = pkt[UDP].dport
                if dport not in ports:
                    return
                radar, assembler = ports[dport]
                payload = bytes(pkt[UDP].payload)
                ts_ms = int(time.time() * 1000)
                pkt_counts[dport] += 1
                self._stats['pkts_received'] += 1
                n = pkt_counts[dport]
                if n <= 3 or n % 500 == 0:
                    log.info("%s pkt #%d  len=%d", radar['name'], n, len(payload))
                self._process_packet(payload, ts_ms, assembler, radar)
            except Exception as e:
                log.debug("Packet handling error (skipping): %s", e)

        log.info("Passive sniff on %s (iface=%s) for ports %s …",
                 self._iface, iface, list(ports))

        def _start_sniffer():
            s = AsyncSniffer(
                iface=iface,
                filter=bpf,
                prn=_on_packet,
                session=IPSession,
                store=False,
            )
            s.start()
            return s

        sniffer = _start_sniffer()

        while not self._stop_event.is_set():
            time.sleep(0.5)
            now = time.monotonic()
            if not getattr(sniffer, 'running', False):
                log.warning("Sniffer stopped unexpectedly — restarting …")
                self._stats['sniffer_restarts'] += 1
                sniffer = _start_sniffer()
                last_warn[0] = now
            elif sum(pkt_counts.values()) == 0 and now - last_warn[0] > 10:
                log.warning("No spoke data received …")
                last_warn[0] = now

        if getattr(sniffer, 'running', False):
            sniffer.stop()

    def _receive_data_mcast(self):
        """Fallback: classic multicast join (sends IGMP, may disrupt MFD)."""
        import select as _select

        radars  = self._radar_info['radars']
        sockets = []
        for r in radars:
            try:
                s = _udp_mcast_socket(r['data_ip'], r['data_port'], self._iface)
                sockets.append((s, r, FrameAssembler()))
                log.info("Subscribed to %s data on %s:%d",
                         r['name'], r['data_ip'], r['data_port'])
            except Exception as e:
                log.error("Cannot open data socket for %s: %s", r['name'], e)

        if not sockets:
            return

        pkt_counts = [0] * len(sockets)
        last_warn  = 0.0
        try:
            while not self._stop_event.is_set():
                fds = [s for s, _, _ in sockets]
                readable, _, _ = _select.select(fds, [], [], 2.0)
                if not readable:
                    now = time.monotonic()
                    if now - last_warn > 10:
                        log.warning("No spoke data received …")
                        last_warn = now
                    continue
                for sock in readable:
                    idx = next(i for i, (s, _, _) in enumerate(sockets) if s is sock)
                    _, radar, assembler = sockets[idx]
                    try:
                        data, _ = sock.recvfrom(65536)
                    except (socket.timeout, OSError) as e:
                        log.warning("recvfrom: %s", e)
                        continue
                    pkt_counts[idx] += 1
                    n = pkt_counts[idx]
                    if n <= 3 or n % 500 == 0:
                        log.info("%s pkt #%d  len=%d", radar['name'], n, len(data))
                    self._process_packet(data, int(time.time() * 1000), assembler, radar)
        finally:
            for s, _, _ in sockets:
                s.close()

    # ── Packet processing ──────────────────────────────────────────────────
    def _process_packet(self, data: bytes, ts_ms: int,
                        assembler: FrameAssembler, radar: dict):
        if len(data) < FRAME_HDR_LEN + RADAR_LINE_LEN:
            log.debug("Short packet from %s: %d bytes (need %d)",
                      radar['name'], len(data), FRAME_HDR_LEN + RADAR_LINE_LEN)
            self._stats['pkts_short'] += 1
            return

        n_spokes = (len(data) - FRAME_HDR_LEN) // RADAR_LINE_LEN
        offset = FRAME_HDR_LEN

        for _ in range(n_spokes):
            if offset + RADAR_LINE_LEN > len(data):
                break

            hdr = data[offset:offset + SPOKE_HDR_LEN]
            spoke_bytes = data[offset + SPOKE_HDR_LEN:offset + RADAR_LINE_LEN]
            offset += RADAR_LINE_LEN

            header_len = hdr[0]
            status     = hdr[1]
            self._stats['spokes_received'] += 1
            if header_len != 0x18:
                log.debug("Spoke dropped: unexpected header_len=0x%02x", header_len)
                self._stats['spokes_bad_header'] += 1
                continue
            if status not in (0x02, 0x12):
                log.debug("Spoke dropped: unrecognised status=0x%02x", status)
                self._stats['spokes_bad_status'] += 1
                continue

            large_range, = struct.unpack_from('<H', hdr, 6)
            angle_raw,   = struct.unpack_from('<H', hdr, 8)
            small_range, = struct.unpack_from('<H', hdr, 12)

            result = assembler.feed_spoke(angle_raw, spoke_bytes,
                                          large_range, small_range, ts_ms)
            if result:
                grid, grid_raw, bearings, range_m, frame_ts, rot_ms = result
                if range_m <= 0:
                    continue
                self._stats['frames_complete'] += 1
                nav = self._nav.snapshot()
                self._logger.log_frame(
                    polar_grid=grid,
                    polar_grid_raw=grid_raw,
                    bearing_deg=bearings,
                    range_m=range_m,
                    timestamp_ms=frame_ts,
                    nav_snap=nav,
                    radar_ip=radar['data_ip'],
                    serial_no=radar['serial'],
                    radar_name=radar['name'],
                    radar_id=radar['index'],
                    rotation_period_ms=rot_ms,
                )
