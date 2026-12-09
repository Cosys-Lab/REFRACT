#!/bin/bash
# One-time setup for the REFRACT radar logger.
# Run as normal user (not sudo) — network setup will sudo internally.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$(id -u)" -eq 0 ]; then
    echo "ERROR: run as normal user, not root. This script will sudo when needed."
    exit 1
fi

echo "=== REFRACT setup ==="

# 1. System dependencies (python3-venv required on Debian/Ubuntu)
if ! python3 -m ensurepip --version &>/dev/null; then
    echo "[+] Installing python3-venv (ensurepip not available)..."
    sudo apt-get update
    sudo apt-get install -y python3-venv
fi

# 2. Python venv — recreate if missing or broken (no pip)
if [ -d "$SCRIPT_DIR/.venv" ] && [ ! -f "$SCRIPT_DIR/.venv/bin/pip" ]; then
    echo "[!] Broken venv detected (no pip) — removing and recreating..."
    rm -rf "$SCRIPT_DIR/.venv"
fi

if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "[+] Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
else
    echo "[OK] Virtual environment already exists"
fi

echo "[+] Installing Python dependencies..."
"$SCRIPT_DIR/.venv/bin/pip" install --quiet --upgrade pip
"$SCRIPT_DIR/.venv/bin/pip" install --quiet -r "$SCRIPT_DIR/requirements.txt"
echo "[OK] Python dependencies installed"

# 3. Network setup (needs sudo)
echo ""
echo "[+] Running network setup (will prompt for sudo)..."
sudo bash "$SCRIPT_DIR/setup_network.sh"

echo ""
echo "=== Setup complete ==="
echo "Run the logger with:"
echo "  ./run_default_logger.sh"
echo "  ./run_default_logger.sh --env harbor"
