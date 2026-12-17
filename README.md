# Motion Camera

**A simple, local-first, motion-triggered camera recorder for Linux.** Detect movement with a webcam, save video clips, optionally record microphone audio, and keep everything on your own computer.

> This project is in early development. Hardware support varies; please report compatibility issues using the GitHub issue templates.

## What it does

- Automatically searches `/dev/video*` for a working camera (or accepts an explicit device).
- Uses OpenCV MOG2 background subtraction for motion detection.
- Reduces analysis frequency while idle; analyzes every frame during an event.
- Records the camera's configured resolution and frame rate on motion.
- Optionally records microphone audio through ALSA and combines it with video using FFmpeg.
- Keeps recording for a configurable post-motion interval.
- Stores recordings locally; no cloud, telemetry, streaming, or automatic uploads.
- Includes a local diagnostic-report script for opt-in bug reports.

## Quick install (Ubuntu / Debian)

1. Download or clone this repository.
2. Open a terminal in the project directory.
3. Run:

   ```bash
   sudo bash adriawatch-install.sh
   ```

4. Log out and back in once so your account receives the `video` and `audio` group permissions.
5. Start recording when ready:

   ```bash
   sudo systemctl enable --now motion-camera.service
   ```

6. Stop recording:

   ```bash
   sudo systemctl disable --now motion-camera.service
   ```

The installer does not automatically start the camera. You explicitly start it after installation.

## Recordings and logs

- `/opt/motion-camera/recordings/`
- `/opt/motion-camera/logs/`

Keep these private. They may contain sensitive images and conversations.

## Configuration

Edit `/etc/default/motion-camera` and change `MOTION_CAMERA_ARGS`. Example:

```bash
MOTION_CAMERA_ARGS="--camera auto --audio-device default --width 1280 --height 720 --fps 15 --post-roll 30 --max-gb 15"
```

Available options:

- `--camera auto` or a device path such as `/dev/video0`
- `--audio-device default` (ALSA device name)
- `--width`, `--height`, `--fps`
- `--post-roll` seconds after the last motion
- `--max-gb` storage limit
- `--no-audio` to disable microphone recording

After editing the configuration, restart the service:

```bash
sudo systemctl restart motion-camera.service
```

Camera capabilities differ. A device may silently select a lower resolution or frame rate than requested.

## Diagnostics and feedback

Run:

```bash
bash diagnostics.sh
```

This creates a text report on your computer only. **Nothing is sent automatically.** Review and redact it before attaching it to a [bug report](https://github.com/umc27/Motion-Camera/issues/new/choose). Never upload recordings, private audio, passwords, access tokens, or unreviewed logs.

Feature requests and bug reports are welcome. Tell us your Linux distribution, camera model, what you tried, and the exact error.

## Uninstall

```bash
sudo bash adriawatch-uninstall.sh
```

The uninstaller removes the service but deliberately keeps recordings and program files. Delete them yourself only if you no longer need them.

## Requirements

- Linux with Video4Linux2 (V4L2)
- Python 3 and OpenCV (`python3-opencv`)
- FFmpeg
- ALSA utilities (`alsa-utils`) for microphone recording
- A webcam and, optionally, a microphone

The installer currently targets Ubuntu and Debian-based distributions. Other Linux distributions may work but require manual dependency installation.

## Privacy and consent

Use only where you have the right to record. Inform people who may be recorded and follow local privacy and audio-recording laws. Audio recording can be disabled with `--no-audio`.

## License

MIT. See [LICENSE](LICENSE).
