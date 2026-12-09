#!/bin/bash
# Run the radar logger (needs CAP_NET_RAW for passive packet capture).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python3.12"
exec sudo "$PYTHON" "$SCRIPT_DIR/main.py" "$@"
