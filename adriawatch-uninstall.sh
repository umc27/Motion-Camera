#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID -ne 0 ]]; then echo "Run with: sudo bash adriawatch-uninstall.sh"; exit 1; fi
systemctl disable --now motion-camera.service 2>/dev/null || true
rm -f /etc/systemd/system/motion-camera.service /etc/default/motion-camera
systemctl daemon-reload
systemctl reset-failed
cat <<'MSG'
Motion Camera service removed. The files in /opt/motion-camera were kept,
so recordings are not deleted. Remove that directory manually only if desired.
MSG
