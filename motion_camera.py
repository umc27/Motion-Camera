#!/usr/bin/python3
import cv2
import os
import sys
import time
import signal
import logging
import subprocess
import argparse
import glob
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parent
RECORDS = ROOT / "recordings"
LOGS = ROOT / "logs"
DEFAULT_WIDTH, DEFAULT_HEIGHT, DEFAULT_FPS = 640, 480, 10
DEFAULT_POST_ROLL = 30
DEFAULT_MAX_GB = 15
MOTION_PIXELS = 2600
MOTION_HITS = 2
IDLE_ANALYSIS_EVERY = 2


def parse_args():
    parser = argparse.ArgumentParser(description="Local motion-triggered camera recorder")
    parser.add_argument("--camera", default="auto", help="Camera device path or 'auto'")
    parser.add_argument("--audio-device", default="default", help="ALSA capture device")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--post-roll", type=int, default=DEFAULT_POST_ROLL)
    parser.add_argument("--max-gb", type=float, default=DEFAULT_MAX_GB)
    parser.add_argument("--no-audio", action="store_true", help="Disable microphone recording")
    return parser.parse_args()


ARGS = parse_args()
CAMERA = ARGS.camera
AUDIO_DEVICE = ARGS.audio_device
WIDTH, HEIGHT, FPS = ARGS.width, ARGS.height, ARGS.fps
POST_ROLL = ARGS.post_roll
MAX_BYTES = int(ARGS.max_gb * 1024**3)

for p in (RECORDS, LOGS):
    p.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler(LOGS / f"camera-{datetime.now():%Y-%m-%d}.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("home-camera")
stop_requested = False

def stop_handler(signum, frame):
    global stop_requested
    stop_requested = True

signal.signal(signal.SIGTERM, stop_handler)
signal.signal(signal.SIGINT, stop_handler)

def used_bytes():
    total = 0
    for f in RECORDS.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total

def start_audio(path):
    out = open(LOGS / "arecord-last.log", "ab", buffering=0)
    try:
        proc = subprocess.Popen(
            ["/usr/bin/arecord", "-q", "-D", AUDIO_DEVICE, "-f", "S16_LE",
             "-r", "44100", "-c", "2", str(path)],
            stdin=subprocess.DEVNULL, stdout=out, stderr=out,
            start_new_session=True,
        )
        time.sleep(0.5)
        if proc.poll() is not None:
            log.error("AUDIO_START_FAILED exit=%s; see arecord-last.log", proc.returncode)
            out.close()
            return None, None
        return proc, out
    except Exception:
        out.close()
        log.exception("AUDIO_START_EXCEPTION")
        return None, None

def finish_audio(proc, out):
    if proc is None:
        return
    try:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=8)
    except Exception:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    if out:
        out.close()

def mux(video, audio, final):
    if audio and audio.exists() and audio.stat().st_size > 44:
        cmd = ["/usr/bin/ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
               "-y", "-i", str(video), "-i", str(audio),
               "-c:v", "copy", "-c:a", "aac", "-b:a", "96k",
               "-shortest", str(final)]
    else:
        cmd = ["/usr/bin/ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
               "-y", "-i", str(video), "-c", "copy", str(final)]
    result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=90)
    if result.returncode == 0 and final.exists() and final.stat().st_size > 0:
        video.unlink(missing_ok=True)
        if audio:
            audio.unlink(missing_ok=True)
        log.info("CLIP_SAVED file=%s bytes=%d audio=%s", final.name, final.stat().st_size,
                 bool(audio and not audio.exists()))
        return True
    log.error("MUX_FAILED video=%s error=%s", video, result.stderr.decode(errors="replace")[-500:])
    return False

def main():
    global CAMERA
    deadline = time.monotonic() + RUN_HOURS * 3600 if RUN_HOURS is not None else float("inf")
    cap = None
    while not stop_requested and time.monotonic() < deadline:
        candidates = [CAMERA] if CAMERA != "auto" else sorted(glob.glob("/dev/video*"))
        for candidate in candidates:
            index = int(candidate.rsplit("video", 1)[-1]) if candidate.startswith("/dev/video") else candidate
            try:
                test_cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
                if test_cap.isOpened():
                    ok, _ = test_cap.read()
                    if ok:
                        cap = test_cap
                        CAMERA = candidate
                        break
                test_cap.release()
            except (ValueError, cv2.error):
                continue
        if cap is not None:
            break
        log.error("CAMERA_OPEN_FAILED; retry in 10 seconds")
        time.sleep(10)
    if cap is None or not cap.isOpened():
        log.error("CAMERA_UNAVAILABLE")
        return 2

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, FPS)
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    log.info("CAMERA_READY device=%s resolution=%sx%s fps_target=%s duration_hours=%s",
             CAMERA, actual_w, actual_h, FPS, RUN_HOURS if RUN_HOURS is not None else "unlimited")

    subtractor = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=32, detectShadows=False)
    active = False
    hits = 0
    last_motion = 0.0
    video_proc = audio_proc = audio_log = None
    video_path = audio_path = final_path = None
    frames = 0
    seen_frames = 0
    last_storage_check = 0.0

    def end_event():
        nonlocal active, video_proc, audio_proc, audio_log, video_path, audio_path, final_path, frames
        if not active:
            return
        try:
            if video_proc and video_proc.stdin:
                video_proc.stdin.close()
            if video_proc:
                rc = video_proc.wait(timeout=20)
                if rc != 0:
                    log.error("VIDEO_ENCODER_EXIT code=%s", rc)
        except Exception:
            log.exception("VIDEO_FINALIZE_ERROR")
            if video_proc:
                video_proc.kill()
        finish_audio(audio_proc, audio_log)
        if video_path and video_path.exists():
            mux(video_path, audio_path, final_path)
        log.info("EVENT_END frames=%d", frames)
        active = False
        video_proc = audio_proc = audio_log = None
        video_path = audio_path = final_path = None
        frames = 0

    try:
        while not stop_requested and time.monotonic() < deadline:
            ok, frame = cap.read()
            if not ok:
                log.warning("CAMERA_FRAME_FAILED")
                time.sleep(1)
                continue
            seen_frames += 1
            now = time.monotonic()
            # Save CPU while idle: analyze every second frame (about 5 FPS).
            # Once motion is detected, analyze every frame (up to 10 FPS).
            analyze_frame = active or (seen_frames % IDLE_ANALYSIS_EVERY == 0)
            motion = False
            if analyze_frame:
                small = cv2.resize(frame, (320, 240))
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                gray = cv2.GaussianBlur(gray, (5, 5), 0)
                mask = subtractor.apply(gray)
                _, mask = cv2.threshold(mask, 240, 255, cv2.THRESH_BINARY)
                motion = seen_frames > 30 and cv2.countNonZero(mask) > MOTION_PIXELS

                if motion:
                    hits += 1
                    last_motion = now
                else:
                    hits = max(0, hits - 1)

            if not active and hits >= MOTION_HITS:
                if used_bytes() >= MAX_BYTES:
                    log.error("STORAGE_LIMIT_REACHED limit_gb=%s; stopping capture", ARGS.max_gb)
                    break
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                video_path = RECORDS / f"{stamp}.video.mp4"
                audio_path = RECORDS / f"{stamp}.audio.wav"
                final_path = RECORDS / f"{stamp}.mp4"
                cmd = ["/usr/bin/ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                       "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                       "-video_size", f"{actual_w}x{actual_h}", "-framerate", str(FPS),
                       "-i", "pipe:0", "-an", "-c:v", "libx264", "-preset", "ultrafast",
                       "-crf", "20", "-pix_fmt", "yuv420p", str(video_path)]
                video_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                audio_proc, audio_log = (None, None) if ARGS.no_audio else start_audio(audio_path)
                active = True
                frames = 0
                log.info("MOTION_START video=%s audio=%s", video_path.name,
                         "recording" if audio_proc else "unavailable")

            if active:
                try:
                    video_proc.stdin.write(frame.tobytes())
                    frames += 1
                except (BrokenPipeError, OSError):
                    log.exception("VIDEO_WRITE_FAILED")
                    end_event()
                    continue
                if now - last_motion >= POST_ROLL:
                    end_event()

            if now - last_storage_check >= 10:
                last_storage_check = now
                if used_bytes() >= MAX_BYTES and not active:
                    log.error("STORAGE_LIMIT_REACHED limit_gb=%s; stopping capture", ARGS.max_gb)
                    break

        end_event()
    finally:
        cap.release()
    log.info("CAMERA_STOPPED reason=%s", "requested" if stop_requested else "storage_limit")
    return 0

if __name__ == "__main__":
    sys.exit(main())
