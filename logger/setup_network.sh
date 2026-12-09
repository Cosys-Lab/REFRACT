#!/bin/bash
# Setup network for Navico HALO radar logger.
# Run once with sudo — persistent across reboots.
set -e

IFACE="enx6c1ff76aeb28"
MCAST_NET="236.0.0.0/8"
PYTHON="$(readlink -f "$(which python3)")"

echo "=== Navico HALO network setup ==="

# 1. Multicast route
if ip route show | grep -q "$MCAST_NET"; then
    echo "[OK] Multicast route $MCAST_NET already present"
else
    ip route add "$MCAST_NET" dev "$IFACE"
    echo "[+]  Added multicast route $MCAST_NET dev $IFACE"
fi

# 2. UFW rule
if ufw status | grep -q "on $IFACE"; then
    echo "[OK] UFW rule for $IFACE already present"
else
    ufw allow in on "$IFACE"
    echo "[+]  Added UFW rule: allow in on $IFACE"
fi

# 3. Persist the route via rc.local
RC=/etc/rc.local
if [ ! -f "$RC" ]; then
    cat > "$RC" <<EOF
#!/bin/sh
ip route add $MCAST_NET dev $IFACE 2>/dev/null || true
exit 0
EOF
    chmod +x "$RC"
    echo "[+]  Created $RC with persistent route"
elif grep -q "$MCAST_NET" "$RC"; then
    echo "[OK] Persistent route already in $RC"
else
    sed -i "s|^exit 0|ip route add $MCAST_NET dev $IFACE 2>/dev/null || true\nexit 0|" "$RC"
    echo "[+]  Added persistent route to $RC"
fi

# 4. Sudoers rule so the venv Python runs without a password prompt
SUDOERS_FILE=/etc/sudoers.d/radar-logger
VENV_PYTHON="$(readlink -f "$(dirname "$0")/../.venv/bin/python3.12" 2>/dev/null || echo "$PYTHON")"
SUDOERS_LINE="${SUDO_USER:-$USER} ALL=(ALL) NOPASSWD: $VENV_PYTHON"
if [ -f "$SUDOERS_FILE" ] && grep -q "$VENV_PYTHON" "$SUDOERS_FILE"; then
    echo "[OK] Sudoers rule already present for $VENV_PYTHON"
else
    echo "$SUDOERS_LINE" > "$SUDOERS_FILE"
    chmod 440 "$SUDOERS_FILE"
    echo "[+]  Added sudoers rule: $SUDOERS_LINE"
fi

echo ""
echo "All done. Run the logger with:"
echo "  ./run.sh --data-addr 236.6.7.8:6678 --interface 169.254.236.121"
