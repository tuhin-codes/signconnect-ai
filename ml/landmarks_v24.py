"""Extract on-device-equivalent hand features and optional body/face ablations."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import cv2
import mediapipe as mp
import numpy as np

FPS = 12
MAX_SIZE = 384
POSE = (0, 11, 12, 13, 14, 15, 16, 23, 24)
FACE = (1, 13, 14, 33, 61, 70, 105, 133, 145, 159, 263, 291, 300, 334, 362, 374, 386)
VISION = mp.tasks.vision


def encode(result, width, height, holistic):
    slots = np.zeros((2, 64), dtype=np.float32)
    aspect = width / height
    if holistic:
        hands = ((0, result.left_hand_landmarks), (1, result.right_hand_landmarks))
    else:
        labeled = sorted(zip(result.handedness, result.hand_landmarks), key=lambda item: -item[0][0].score)
        hands = ((0 if label[0].category_name == 'Left' else 1, points) for label, points in labeled)
    for index, points in hands:
        if len(points) != 21 or slots[index, 0]:
            continue
        slots[index, 0] = 1
        slots[index, 1:] = np.asarray([((p.x-.5)*aspect, p.y-.5, p.z*aspect) for p in points]).ravel()
    if not holistic:
        return slots.ravel()
    extras = []
    for points, indices in ((result.pose_landmarks, POSE), (result.face_landmarks, FACE)):
        for index in indices:
            if len(points) <= index:
                extras.extend((0, 0, 0))
            else:
                landmark = points[index]
                extras.extend(((landmark.x-.5)*aspect, landmark.y-.5, landmark.z*aspect))
    return np.concatenate((slots.ravel(), np.asarray(extras, dtype=np.float32)))


def extract(path, model, holistic):
    cv2.setNumThreads(1)
    options = dict(base_options=mp.tasks.BaseOptions(model_asset_path=str(model)), running_mode=VISION.RunningMode.VIDEO)
    if holistic:
        tracker = mp.solutions.holistic.Holistic(static_image_mode=False, model_complexity=1,
                                               min_detection_confidence=.5, min_tracking_confidence=.5)
    else:
        tracker = VISION.HandLandmarker.create_from_options(VISION.HandLandmarkerOptions(
            **options, num_hands=2, min_hand_detection_confidence=.45, min_hand_presence_confidence=.45,
            min_tracking_confidence=.5))
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    rate = capture.get(cv2.CAP_PROP_FPS)
    if not rate or rate < 1:
        rate = 30
    times, frames = [], []
    frame_number = 0
    next_sample = 0
    try:
        with tracker:
            while capture.grab():
                time = frame_number / rate
                frame_number += 1
                if time + .5 / rate < next_sample:
                    continue
                next_sample += 1/FPS
                ok, raster = capture.retrieve()
                if not ok:
                    break
                height, width = raster.shape[:2]
                ratio = min(1, MAX_SIZE / max(height, width))
                if ratio < 1:
                    raster = cv2.resize(raster, (round(width*ratio), round(height*ratio)), interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(raster, cv2.COLOR_BGR2RGB)
                if holistic:
                    legacy = tracker.process(rgb)
                    result = SimpleNamespace(**{
                        part: getattr(legacy, part).landmark if getattr(legacy, part) else []
                        for part in ('left_hand_landmarks', 'right_hand_landmarks', 'face_landmarks', 'pose_landmarks')
                    })
                else:
                    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    result = tracker.detect_for_video(image, round(time*1000))
                times.append(time*1000)
                frames.append(encode(result, width, height, holistic))
    finally:
        capture.release()
    size = 128 + 3*(len(POSE)+len(FACE)) if holistic else 128
    return np.asarray(times), np.asarray(frames, dtype=np.float32).reshape(-1, size)


def process(item):
    source, relative, cache, model, holistic = item
    output = cache / relative.parent / (relative.name + '.npz')
    if not output.is_file():
        times, frames = extract(source / relative, model, holistic)
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix('.partial.npz')
        np.savez_compressed(temporary, times=times, frames=frames)
        temporary.replace(output)
    return relative


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('model', type=Path)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--holistic', action='store_true')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    with args.manifest.open(newline='') as stream:
        rows = [(args.manifest.parent, Path(row['file']), args.cache, args.model, args.holistic)
                for row in csv.DictReader(stream)]
    if args.jobs == 1:
        for row in rows:
            print(process(row), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for completed in pool.map(process, rows, chunksize=2):
                print(completed, flush=True)
