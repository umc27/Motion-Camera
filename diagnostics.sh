#!/usr/bin/env bash
# Creates a local text report only. It does not upload or transmit anything.
set -euo pipefail
OUT="${1:-motion-camera-diagnostics-$(date +%Y%m%d-%H%M%S).txt}"
{
  echo "Motion Camera diagnostic report"
  echo "Generated: $(date -Is)"
  echo "OS: $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-unknown}")"
  echo "Kernel: $(uname -sr)"
  echo "Architecture: $(uname -m)"
  echo "Python: $(python3 --version 2>&1 || true)"
  echo "OpenCV: $(python3 -c 'import cv2; print(cv2.__version__)' 2>&1 || true)"
  echo "FFmpeg: $(ffmpeg -version 2>&1 | head -n1 || true)"
  echo
  echo "--- Video devices ---"
  ls -l /dev/video* 2>&1 || true
  echo
  echo "--- ALSA capture devices ---"
  arecord -l 2>&1 || true
  echo
  echo "--- User groups ---"
  id 2>&1 || true
  echo
  echo "--- Service status ---"
  systemctl status motion-camera.service --no-pager 2>&1 | head -n 45 || true
  echo
  echo "--- Recent service journal ---"
  journalctl -u motion-camera.service -n 60 --no-pager 2>&1 || true
} > "$OUT"
echo "Diagnostic report created locally: $OUT"
echo "Review it before sharing. It is NOT uploaded automatically."
