#!/bin/bash
# Run the radar logger with the fixed HALO 20 setup.
# Interface: PC Ethernet adapter (169.254.236.121)
# Data addr:  radar multicast (236.6.7.8:6678) — skips discovery
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python3.12"
exec sudo "$PYTHON" "$SCRIPT_DIR/main.py" \
    --interface 169.254.236.121 \
    --data-addr 236.6.7.8:6678 \
    "$@"
