"""Optional local video helpers. The editor works with these imports absent."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


@contextmanager
def capture(data):
    import cv2

    with TemporaryDirectory() as temp:
        path = Path(temp) / "clip.mp4"
        path.write_bytes(data)
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened():
                raise ValueError("OpenCV could not decode this MP4.")
            yield cap, cv2
        finally:
            cap.release()


def browser_preview(data):
    """Transcode a local clip for browsers that lack H.264 support."""
    import imageio_ffmpeg

    with TemporaryDirectory() as temp:
        source = Path(temp) / "source.mp4"
        source.write_bytes(data)
        result = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
             "-i", str(source), "-an", "-vf", "scale='min(960,iw)':-2",
             "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "6",
             "-b:v", "0", "-crf", "34", "-f", "webm", "pipe:1"],
            capture_output=True, check=True, timeout=45,
        )
        return result.stdout


def _boxes(data, start=0, end=None):
    """Yield MP4 box type and payload bounds without decoding frames."""
    end = len(data) if end is None else end
    while start + 8 <= end:
        size = int.from_bytes(data[start:start+4], "big")
        kind = data[start+4:start+8]
        header = 8
        if size == 1:
            if start + 16 > end:
                return
            size = int.from_bytes(data[start+8:start+16], "big")
            header = 16
        if size == 0:
            size = end - start
        if size < header or start + size > end:
            return
        yield kind, start + header, start + size
        start += size


def duration(data):
    for kind, start, end in _boxes(data):
        if kind != b"moov":
            continue
        for child, payload, stop in _boxes(data, start, end):
            if child != b"mvhd" or payload >= stop:
                continue
            version = data[payload]
            if version not in (0, 1):
                continue
            offset, size = (20, 8) if version == 1 else (12, 4)
            index = payload + offset
            if index + 4 + size <= stop:
                scale = int.from_bytes(data[index:index+4], "big")
                ticks = int.from_bytes(data[index+4:index+4+size], "big")
                if scale and 0 < ticks < (1 << (8 * size)) - 1:
                    return ticks / scale
    return None


def frame_at(data, time_s):
    with capture(data) as (cap, cv):
        cap.set(cv.CAP_PROP_POS_MSEC, time_s * 1000)
        ok, frame = cap.read()
        if not ok:
            raise ValueError("Frame unavailable at this timestamp.")
        return cv.cvtColor(frame, cv.COLOR_BGR2RGB)


def check_landmarks(data, model_path, time_s):
    """Compare one actual camera frame to detected MediaPipe landmarks."""
    import cv2 as cv
    import mediapipe as mp

    original = frame_at(data, time_s)
    annotated = original.copy()
    height, width = original.shape[:2]
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)), num_hands=2
    )
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=original)
    with mp.tasks.vision.HandLandmarker.create_from_options(options) as detector:
        result = detector.detect(image)

    for index, hand in enumerate(result.hand_landmarks):
        points = [(round(p.x * (width - 1)), round(p.y * (height - 1))) for p in hand]
        color = ((255, 193, 76), (96, 224, 203))[index]
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7),
                     (7, 8), (5, 9), (9, 10), (10, 11), (11, 12), (9, 13),
                     (13, 14), (14, 15), (15, 16), (13, 17), (17, 18),
                     (18, 19), (19, 20), (0, 17)):
            cv.line(annotated, points[a], points[b], color, 2, cv.LINE_AA)
        for point in points:
            cv.circle(annotated, point, 3, color, -1, cv.LINE_AA)
    return original, annotated, len(result.hand_landmarks)


def suggest(data, model, region, calibration):
    """Find first right-wrist entry into an engineer-defined bin region."""
    import mediapipe as mp

    base = mp.tasks.BaseOptions(model_asset_buffer=model)
    vision = mp.tasks.vision
    opts = vision.HandLandmarkerOptions(
        base_options=base, running_mode=vision.RunningMode.VIDEO, num_hands=2,
    )
    x0, y0, x1, y1 = region
    cm, pixels = calibration
    preview = None
    suggestion = None
    with capture(data) as (cap, cv), vision.HandLandmarker.create_from_options(opts) as detector:
        fps = cap.get(cv.CAP_PROP_FPS)
        if fps <= 0:
            raise ValueError("Video frame rate unavailable.")
        stride = max(1, round(fps / 12))
        origin = None
        for index in range(min(int(fps * 15), int(cap.get(cv.CAP_PROP_FRAME_COUNT)))):
            ok, frame = cap.read()
            if not ok:
                break
            if index % stride:
                continue
            t = index / fps
            rgb = cv.cvtColor(frame, cv.COLOR_BGR2RGB)
            result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), round(t*1000))
            if not result.hand_landmarks:
                origin = None
                continue
            h, w = frame.shape[:2]
            right = None
            for landmarks, categories in zip(result.hand_landmarks, result.handedness):
                label = categories[0].category_name
                color = (33, 97, 165) if label == "Left" else (24, 116, 86)
                for point in landmarks:
                    cv.circle(rgb, (int(point.x*w), int(point.y*h)), 3, color, -1)
                wrist = landmarks[0]
                cv.putText(rgb, label, (int(wrist.x*w), int(wrist.y*h)), cv.FONT_HERSHEY_SIMPLEX, .7, color, 2)
                if label == "Right":
                    right = wrist.x, wrist.y
            cv.rectangle(rgb, (int(x0*w), int(y0*h)), (int(x1*w), int(y1*h)), (220, 122, 50), 2)
            preview = rgb
            if right is None:
                origin = None
                continue
            x, y = right
            inside = x0 <= x <= x1 and y0 <= y <= y1
            if inside and origin:
                a, b, start = origin
                distance = (((x-a)*w)**2 + ((y-b)*h)**2)**.5 * cm / pixels if cm and pixels else None
                suggestion = start, t, None if distance is None else round(distance, 2)
                break
            if not inside and origin is None:
                origin = x, y, t
    return preview, suggestion
