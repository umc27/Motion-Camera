#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Run with: sudo bash adriawatch-install.sh"
  exit 1
fi

TARGET="/opt/motion-camera"
RUN_USER="${SUDO_USER:-}"
if [[ -z "$RUN_USER" || "$RUN_USER" == root ]]; then
  echo "Please run this with sudo from your normal desktop user account."
  exit 1
fi
id "$RUN_USER" >/dev/null

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y python3-opencv ffmpeg alsa-utils v4l-utils
install -d -o "$RUN_USER" -g "$RUN_USER" "$TARGET" "$TARGET/recordings" "$TARGET/logs"
install -m 0755 -o root -g root motion_camera.py "$TARGET/motion_camera.py"

for group in video audio; do
  if getent group "$group" >/dev/null; then
    usermod -aG "$group" "$RUN_USER"
  fi
done

cat > /etc/default/motion-camera <<'ENV'
# Defaults are auto camera selection, ALSA default microphone, 640x480 at 10 FPS.
MOTION_CAMERA_ARGS="--camera auto --audio-device default --width 640 --height 480 --fps 10 --post-roll 30 --max-gb 15"
ENV

cat > /etc/systemd/system/motion-camera.service <<UNIT
[Unit]
Description=Motion Camera local recorder
After=local-fs.target

[Service]
Type=simple
User=$RUN_USER
SupplementaryGroups=video audio
WorkingDirectory=$TARGET
EnvironmentFile=-/etc/default/motion-camera
ExecStart=/usr/bin/python3 $TARGET/motion_camera.py $MOTION_CAMERA_ARGS
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=$TARGET

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
echo
echo "Installed to $TARGET."
echo "Log out and back in once so the video/audio group membership takes effect."
echo "Then start with: sudo systemctl enable --now motion-camera.service"
echo "Recordings: $TARGET/recordings"
echo "Logs: $TARGET/logs"
