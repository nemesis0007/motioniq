"""Render time-synced hand activity and wheel count over the tracked demo."""
import json
from pathlib import Path
import subprocess

import cv2 as cv
import imageio_ffmpeg
import numpy as np

ROOT = Path(__file__).resolve().parent / "data"
INK = (27, 21, 27)
LIGHT = (242, 234, 248)
CYAN = (255, 214, 57)
PINK = (150, 108, 255)


def text(frame, value, point, size, color=LIGHT, weight=2):
    cv.putText(frame, value, point, cv.FONT_HERSHEY_SIMPLEX, size, color, weight, cv.LINE_AA)


def main():
    observations = json.loads((ROOT / "wheel-observations.json").read_text(encoding="utf-8"))
    capture = cv.VideoCapture(str(ROOT / "assembly101-wheel-tracked.webm"))
    if not capture.isOpened():
        raise RuntimeError("Could not open the tracked demo.")
    width = int(capture.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv.CAP_PROP_FPS)
    panel = 148
    output = ROOT / "assembly101-wheel-play-by-play.webm"
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo",
        "-pixel_format", "bgr24", "-video_size", f"{width}x{height + panel}",
        "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libvpx-vp9",
        "-deadline", "realtime", "-cpu-used", "6", "-b:v", "0", "-crf", "27", str(output),
    ]
    frame_number = 0
    try:
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                time_s = frame_number / fps
                phase = next((step for step in observations["phases"]
                              if step["start"] <= time_s < step["end"]), observations["phases"][-1])
                event = next(change for change in reversed(observations["counts"]) if time_s >= change["start"])
                wheel_count = event["wheels"]
                out = np.full((height + panel, width, 3), INK, dtype=np.uint8)
                out[:height] = frame
                cv.line(out, (0, height), (width - 1, height), (138, 103, 153), 2)
                text(out, "LEFT HAND", (24, height + 30), .59, CYAN)
                text(out, phase["left"], (24, height + 61), .77)
                text(out, "RIGHT HAND", (24, height + 99), .59, PINK)
                text(out, phase["right"], (24, height + 131), .77)
                x = width - 253
                pulse = wheel_count > 2 and time_s - event["start"] < 1.5
                cv.rectangle(out, (x, height + 15), (width - 20, height + 130),
                             (72, 52, 101) if pulse else (52, 42, 63), -1)
                text(out, "LOOSE WHEELS", (x + 17, height + 45), .57)
                text(out, str(wheel_count), (x + 16, height + 106), 1.9, (170, 241, 167), 3)
                number_note = "+1 placed" if pulse else "on the bench"
                text(out, number_note, (x + 67, height + 100), .57, LIGHT, 1)
                encoder.stdin.write(out.tobytes())
                frame_number += 1
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("Could not encode the play-by-play demo.")
    finally:
        capture.release()
    print(f"Rendered {frame_number} annotated frames to {output.name}.")


if __name__ == "__main__":
    main()
