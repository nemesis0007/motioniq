"""Build the tracked replay and coverage report for the fixed-camera wheel demo."""
import itertools
import json
import math
from pathlib import Path
import subprocess

import cv2 as cv
import imageio_ffmpeg
import mediapipe as mp

ROOT = Path(__file__).resolve().parent / "data"
SIDES = ("Left", "Right")
COLORS = {"Left": (255, 214, 57), "Right": (150, 108, 255)}
FINGERS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (0, 9, 10, 11, 12),
           (0, 13, 14, 15, 16), (0, 17, 18, 19, 20), (5, 9, 13, 17))
POSE = {"Left": (11, 13, 15), "Right": (12, 14, 16)}


def paint_tag(frame, x, y, text, color):
    width = frame.shape[1]
    size, _ = cv.getTextSize(text, cv.FONT_HERSHEY_SIMPLEX, .58, 2)
    x = max(0, min(x, width - size[0] - 15))
    y = max(30, y)
    cv.rectangle(frame, (x, y - 25), (x + size[0] + 12, y + 2), (25, 20, 24), -1)
    cv.putText(frame, text, (x + 6, y - 6), cv.FONT_HERSHEY_SIMPLEX, .58, color, 2, cv.LINE_AA)


def main():
    vision = mp.tasks.vision
    options = mp.tasks.BaseOptions
    cap = cv.VideoCapture(str(ROOT / "assembly101-wheel-demo.mp4"))
    if not cap.isOpened():
        raise RuntimeError("Could not open the wheel demo.")
    width = int(cap.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv.CAP_PROP_FPS)
    previous = {}
    hands = {side: 0 for side in SIDES}
    arms = hands.copy()
    travel = hands.copy()
    both = frames = 0
    point = lambda mark: (round(mark.x * (width - 1)), round(mark.y * (height - 1)))
    in_view = lambda mark: 0 <= mark.x < 1 and 0 <= mark.y < 1
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo",
           "-pixel_format", "bgr24", "-video_size", f"{width}x{height}",
           "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libvpx-vp9",
           "-deadline", "realtime", "-cpu-used", "6", "-b:v", "0", "-crf", "27",
           str(ROOT / "assembly101-wheel-tracked.webm")]
    try:
        with (
            vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                base_options=options(model_asset_path=str(ROOT / "hand_landmarker.task")),
                running_mode=vision.RunningMode.VIDEO, num_hands=2,
                min_hand_detection_confidence=.35, min_hand_presence_confidence=.4)) as hand_model,
            vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=options(model_asset_path=str(ROOT / "pose_landmarker_lite.task")),
                running_mode=vision.RunningMode.VIDEO, min_pose_detection_confidence=.35,
                min_pose_presence_confidence=.35)) as pose_model,
            subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder,
        ):
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                stamp = round(1000 * frames / fps)
                rgb = cv.cvtColor(frame, cv.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                hand_result = hand_model.detect_for_video(image, stamp)
                pose_result = pose_model.detect_for_video(image, stamp)
                wrists = {}
                if pose_result.pose_landmarks:
                    pose = pose_result.pose_landmarks[0]
                    for side, (i, j, k) in POSE.items():
                        shoulder, elbow, wrist = pose[i], pose[j], pose[k]
                        if wrist.visibility >= .45 and in_view(wrist):
                            wrists[side] = point(wrist)
                        if all(m.visibility >= .48 and in_view(m) for m in (elbow, wrist)):
                            arms[side] += 1
                            cv.line(frame, point(elbow), point(wrist), COLORS[side], 4, cv.LINE_AA)
                            cv.circle(frame, point(elbow), 5, COLORS[side], -1, cv.LINE_AA)
                            if shoulder.visibility >= .55 and in_view(shoulder):
                                cv.line(frame, point(shoulder), point(elbow), COLORS[side], 4, cv.LINE_AA)
                current = {}
                tracks = hand_result.hand_landmarks
                preferred = [items[0].category_name for items in hand_result.handedness]
                if tracks:
                    def score(sides):
                        return sum(min(math.dist(point(track[0]), wrists[side]), 120)
                                   if side in wrists else 75 + 30 * (side != hint)
                                   for track, side, hint in zip(tracks, sides, preferred))

                    # The operator faces the camera in this fixed, unmirrored clip.
                    # Use lateral order when wrists are well separated and reserve the
                    # model and pose match for close contacts.
                    if len(tracks) == 2 and abs(tracks[0][0].x - tracks[1][0].x) > .055:
                        sides = SIDES if tracks[0][0].x > tracks[1][0].x else SIDES[::-1]
                    elif len(tracks) == 1 and tracks[0][0].x < .45:
                        sides = ("Right",)
                    else:
                        sides = min(itertools.permutations(SIDES, len(tracks)), key=score)
                    for track, side in zip(tracks, sides):
                        if not in_view(track[0]):
                            continue
                        points = [point(mark) for mark in track]
                        current[side] = points[0]
                        hands[side] += 1
                        if side in previous:
                            displacement = math.dist(previous[side], points[0])
                            if displacement <= .1 * width:
                                travel[side] += displacement
                        for chain in FINGERS:
                            for a, b in zip(chain, chain[1:]):
                                cv.line(frame, points[a], points[b], COLORS[side], 2, cv.LINE_AA)
                        for xy in points:
                            cv.circle(frame, xy, 3, COLORS[side], -1, cv.LINE_AA)
                        paint_tag(frame, points[0][0] - 35, points[0][1] - 10,
                                  side.upper() + " HAND", COLORS[side])
                both += len(current) == 2
                previous = current
                paint_tag(frame, 10, 34, "MEDIAPIPE HANDS + POSE", (246, 238, 230))
                paint_tag(frame, 10, height - 12, f"{stamp / 1000:05.2f} s | {len(current)} hands detected",
                          (246, 238, 230))
                encoder.stdin.write(frame.tobytes())
                frames += 1
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("Could not encode tracked playback.")
    finally:
        cap.release()
    report = {"frames": frames, "fps": fps, "duration_s": round(frames / fps, 2),
              "both_hands_frames": both, "hand_frames": hands, "forearm_frames": arms,
              "wrist_travel_px": {side: round(value) for side, value in travel.items()}}
    (ROOT / "assembly101-wheel-metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
