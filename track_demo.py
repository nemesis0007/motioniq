"""Render an OpenCV color-tracking overlay for the bundled camera demo."""
from collections import deque
from pathlib import Path
import subprocess

import cv2 as cv
import imageio_ffmpeg
import numpy as np

ROOT = Path(__file__).resolve().parent / "data"


def track(input_path, output_path):
    capture = cv.VideoCapture(str(input_path))
    fps = capture.get(cv.CAP_PROP_FPS)
    width = int(capture.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv.CAP_PROP_FRAME_HEIGHT))
    if not fps or not width or not height:
        capture.release()
        raise ValueError("Could not read the camera demo.")
    trail = deque(maxlen=24)
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (11, 11))
    color = (93, 238, 113)
    frames = detections = 0
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo",
        "-pixel_format", "bgr24", "-video_size", f"{width}x{height}",
        "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libvpx-vp9",
        "-deadline", "realtime", "-cpu-used", "6", "-b:v", "0", "-crf", "28",
        str(output_path),
    ]
    try:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                frames += 1
                hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)
                lower = cv.inRange(hsv, (0, 105, 65), (10, 255, 255))
                upper = cv.inRange(hsv, (160, 92, 60), (179, 255, 255))
                mask = cv.morphologyEx(lower | upper, cv.MORPH_CLOSE, kernel)
                contours, _ = cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
                # This fixed camera demo confines detection to the assembly area.
                # It excludes the red printed diagrams and the colored rig at the edges.
                visible = []
                for contour in contours:
                    x, y, w, h = cv.boundingRect(contour)
                    center_x, center_y = x + w / 2, y + h / 2
                    if (cv.contourArea(contour) >= 320
                            and .23 * width < center_x < .64 * width
                            and .19 * height < center_y < .69 * height):
                        visible.append(contour)
                hit = max(visible, key=cv.contourArea, default=None)
                if hit is not None:
                    detections += 1
                    x, y, w, h = cv.boundingRect(hit)
                    center = (x + w // 2, y + h // 2)
                    trail.append(center)
                    cv.rectangle(frame, (x, y), (x + w, y + h), color, 3)
                    label_y = max(28, y)
                    cv.rectangle(frame, (x, label_y - 28), (min(x + 228, width - 1), label_y), color, -1)
                    cv.putText(frame, "ID 01 | Red assembly part", (x + 5, label_y - 8),
                               cv.FONT_HERSHEY_SIMPLEX, .56, (15, 25, 15), 2, cv.LINE_AA)
                    cv.polylines(frame, [np.array(trail, dtype=np.int32)], False, color, 2)
                    cv.circle(frame, center, 4, (255, 255, 255), -1)
                else:
                    trail.clear()
                cv.rectangle(frame, (15, 14), (296, 52), (23, 19, 22), -1)
                status = "TARGET DETECTED" if hit is not None else "TARGET LOST"
                cv.putText(frame, f"OPENCV / {status}", (27, 40),
                           cv.FONT_HERSHEY_SIMPLEX, .68, color, 2, cv.LINE_AA)
                encoder.stdin.write(frame.tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("Could not encode the tracked demo.")
    finally:
        capture.release()
    return detections, frames


if __name__ == "__main__":
    seen, total = track(ROOT / "assembly101-camera-demo.mp4",
                        ROOT / "assembly101-object-tracking.webm")
    print(f"Object detected in {seen} of {total} frames.")
