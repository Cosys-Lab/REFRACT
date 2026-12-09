# Network Setup for Navico HALO Logger

## Problem

The radar sends spoke data as large (~17 kB) UDP multicast packets to `236.6.7.8:6678`,
fragmented across ~12 IP frames. Three things block reception by default:

1. **No multicast route** — the kernel has no route for `236.0.0.0/8` and won't deliver
   packets on the right interface.
2. **UFW firewall** — the default INPUT policy is DROP, blocking all incoming traffic
   on the radar Ethernet interface.
3. **CAP_NET_RAW** — scapy's AF_PACKET capture requires elevated privileges.

## One-time setup

```bash
sudo bash logger/setup_network.sh
```

Idempotent — safe to run multiple times. Also run after reboot until `/etc/rc.local`
persistence is confirmed working.

## What the script does

| Step | Action |
|------|--------|
| 1 | `ip route add 236.0.0.0/8 dev enx6c1ff76aeb28` — multicast route |
| 2 | `ufw allow in on enx6c1ff76aeb28` — open firewall on radar interface |
| 3 | Writes `/etc/rc.local` to persist the route across reboots |
| 4 | Adds `/etc/sudoers.d/radar-logger` so the venv Python runs without a password |

## Interface details

| Item | Value |
|------|-------|
| Radar Ethernet interface | `enx6c1ff76aeb28` |
| This PC's IP | `169.254.236.121` (link-local, APIPA — no DHCP server) |
| Radar IP | `169.254.236.64` |
| MFD IP | `169.254.202.2` |
| Radar spoke data address | `236.6.7.8:6678` |
| Discovery address | `236.6.7.5:6878` |

## Why scapy (passive sniffing) instead of multicast join

The classic approach — joining a multicast group via `IP_ADD_MEMBERSHIP` — sends an
IGMP membership report to the network. The HALO radar interprets this as a new
subscriber and expects keepalive packets (the MFD sends 2-byte keepalives to
`236.6.7.10:6680` regularly). When no keepalive arrives from our logger, the radar
disrupts the data stream for ALL subscribers — causing the MFD to lose radar data.

The scapy approach uses `AF_PACKET` (same as tcpdump) to read raw Ethernet frames
directly, bypassing the IP stack entirely. No IGMP is ever sent, the radar never
learns about this subscriber, and the MFD continues to work normally.

## Why not setcap on the Python binary

`setcap cap_net_raw+eip python3.12` grants the capability but Python then drops the
venv's `sys.path` for security, so packages like scapy and h5py are not found.
The sudoers NOPASSWD approach avoids this entirely.

## Manual steps (if script fails)

```bash
# Multicast route
sudo ip route add 236.0.0.0/8 dev enx6c1ff76aeb28

# Firewall
sudo ufw allow in on enx6c1ff76aeb28

# Sudoers (replace path with actual venv python)
echo "jan ALL=(ALL) NOPASSWD: /home/jan/Steckelbaars/radar_pi/.venv/bin/python3.12" \
  | sudo tee /etc/sudoers.d/radar-logger
sudo chmod 440 /etc/sudoers.d/radar-logger
```

## Verifying reception

```bash
# Should show packets from 169.254.236.64 to 236.6.7.8
sudo tcpdump -i enx6c1ff76aeb28 -n udp

# Should show 080706EC (= 236.6.7.8) in the IGMP table when logger is running
cat /proc/net/igmp | grep -A5 enx6c1ff76
```
