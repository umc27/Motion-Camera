# Motion Camera

A local, motion-triggered webcam recorder for Linux. It uses OpenCV background subtraction to detect movement, then records video and microphone audio to local MP4 clips.

## Features

- OpenCV MOG2 motion detection using a 320x240 analysis frame.
- Low-load idle mode: analyze every second frame (about 5 FPS when the camera runs at 10 FPS).
- Event mode: analyze every frame and record the camera's configured 640x480 stream at up to 10 FPS.
- H.264 video encoding (CRF 20, `ultrafast` preset); AAC audio in the final MP4.
- Microphone audio capture via ALSA at 44.1 kHz stereo while an event is active.
- 30-second post-motion recording tail.
- Runs until manually stopped or the 15 GiB recording-storage limit is reached.
- Local-only: no streaming, cloud upload, or remote access.

## Requirements

Ubuntu/Debian packages:

```bash
sudo apt update
sudo apt install python3-opencv ffmpeg alsa-utils v4l-utils
```

The user running the program needs access to the `video` and `audio` groups and the camera/microphone devices.

## Run manually

```bash
python3 motion_camera.py
```

By default, the script expects the camera at `/dev/video0` and the ALSA capture device at `hw:0,0`. Review and adjust these constants near the top of `motion_camera.py` for your hardware.

## Output

- `recordings/`: motion-triggered MP4 clips (created automatically).
- `logs/`: runtime logs (created automatically).

Do not commit recordings or logs. They may contain private audio/video.

## Notes

This project was developed for a specific HP Webcam-50 / Ubuntu setup. Actual resolution and frame rate depend on camera capabilities. The current tested configuration is 640x480 at 10 FPS.
