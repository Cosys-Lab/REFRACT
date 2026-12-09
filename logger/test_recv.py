#!/usr/bin/env python3
"""Minimal test: join 236.6.7.8:6678 and print incoming packets."""
import socket, struct, sys

IFACE_IP = sys.argv[1] if len(sys.argv) > 1 else '169.254.236.121'
GROUP    = '236.6.7.8'
PORT     = 6678

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
s.bind(('', PORT))

mreq = socket.inet_aton(GROUP) + socket.inet_aton(IFACE_IP)
try:
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
    print(f"Joined {GROUP} on {IFACE_IP} — waiting for packets on port {PORT} ...")
except OSError as e:
    print(f"FAILED to join multicast: {e}")
    sys.exit(1)

import subprocess
igmp = subprocess.check_output('cat /proc/net/igmp', shell=True, text=True)
print("IGMP memberships:")
print(igmp)

frag = subprocess.check_output('netstat -s 2>/dev/null | grep -i reassem || cat /proc/net/snmp | grep Frag', shell=True, text=True)
print("Fragment stats:")
print(frag)

s.settimeout(5.0)
count = 0
while True:
    try:
        data, addr = s.recvfrom(65536)
        count += 1
        print(f"#{count}  from {addr}  len={len(data)}  hdr={data[:4].hex()}")
    except socket.timeout:
        print("(5 s timeout — no packets)")
