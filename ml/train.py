"""Fit and evaluate a small temporal classifier over MediaPipe landmarks."""
import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler

STEPS = 12
FPS = 12
FRAME_SIZE = 128
TRACKER = None


def extract(path):
    global TRACKER
    cv2.setNumThreads(1)
    if TRACKER is None:
        TRACKER = mp.solutions.hands.Hands(static_image_mode=True, max_num_hands=2,
                                        model_complexity=1, min_detection_confidence=.5)
    video = cv2.VideoCapture(str(path))
    fps = video.get(cv2.CAP_PROP_FPS) or 30
    frames, index, next_at = [], 0, 0
    try:
        while video.grab():
            timestamp = index / fps
            index += 1
            if timestamp + .5 / fps < next_at:
                continue
            next_at += 1 / FPS
            ok, raster = video.retrieve()
            if not ok:
                break
            height, width = raster.shape[:2]
            if max(height, width) > 640:
                ratio = 640 / max(height, width)
                raster = cv2.resize(raster, (round(width * ratio), round(height * ratio)))
            result = TRACKER.process(cv2.cvtColor(raster, cv2.COLOR_BGR2RGB))
            vector = np.zeros(FRAME_SIZE)
            aspect = width / height
            for hand, handedness in zip(result.multi_hand_landmarks or (), result.multi_handedness or ()):
                offset = 0 if handedness.classification[0].label == "Right" else 64
                if vector[offset]:
                    continue
                vector[offset] = 1
                for joint, point in enumerate(hand.landmark):
                    start = offset + 1 + joint * 3
                    vector[start:start + 3] = ((point.x - .5) * aspect, point.y - .5, point.z * aspect)
            frames.append(vector)
    finally:
        video.release()
    return np.asarray(frames).reshape(-1, FRAME_SIZE)


def normalize(frames):
    frames = frames.copy()
    hands = frames.reshape(-1, 2, 64)
    visible = hands[:, :, 0] == 1
    points = hands[:, :, 1:].reshape(-1, 2, 21, 3)
    wrists = points[:, :, 0][visible]
    palm = points[:, :, 9][visible]
    center = np.median(wrists, axis=0)
    scale = max(np.median(np.linalg.norm(palm[:, :2] - wrists[:, :2], axis=1)), .035)
    points[visible, :, :2] -= center[:2]
    points[visible] /= scale
    return frames


def sample(frames, feature_mode):
    if len(frames) < 6 or np.mean((frames[:, 0] + frames[:, 64]) > 0) < .4:
        return None
    if feature_mode == "centered":
        frames = normalize(frames)
    positions = np.floor(np.linspace(0, len(frames) - 1, STEPS) + .5).astype(int)
    return frames[positions].flatten()


def load_row(row):
    path, split, label, signer, cache = row
    cached = cache / path.parent.name / f"{path.name}.npy" if cache else None
    if cached and cached.is_file():
        frames = np.load(cached, allow_pickle=False)
    else:
        frames = extract(path)
        if cached:
            cached.parent.mkdir(parents=True, exist_ok=True)
            np.save(cached, frames, allow_pickle=False)
    return path, split, label, signer, frames


def augment(frames):
    yield frames
    if len(frames) >= 12:
        yield frames[2:-2]
        yield frames[:-3]
        yield frames[3:]
    # Moderate global translation compensates for camera framing changes.
    for dx, dy in ((.07, -.05), (-.07, .05)):
        shifted = frames.copy()
        for offset in (0, 64):
            present = shifted[:, offset] == 1
            shifted[present, offset + 1:offset + 64:3] += dx
            shifted[present, offset + 2:offset + 64:3] += dy
        yield shifted


def classify(probabilities, labels, score, margin):
    order = np.argsort(probabilities, axis=1)[:, -2:]
    rows = np.arange(len(order))
    best, second = order[:, 1], order[:, 0]
    keep = ((probabilities[rows, best] >= score) &
            (probabilities[rows, best] - probabilities[rows, second] >= margin) &
            (np.isfinite(probabilities[rows, best])))
    return np.where(keep, labels[best], "ABSTAIN")


def variants(frames, feature_mode):
    trims = {int(np.floor(len(frames) * fraction + .5)) for fraction in (0, .04, .08, .12)}
    return [sample(frames[trim:len(frames) - trim], feature_mode) for trim in sorted(trims)]


def evaluate(features, actual, model, scaler, score, margin):
    expected = np.asarray(actual)
    valid = np.asarray([any(value is not None for value in window) for window in features])
    decisions = np.full(len(expected), "ABSTAIN", dtype="<U40")
    samples = [(index, value) for index, window in enumerate(features)
               for value in window if value is not None]
    if samples:
        probabilities = model.predict_proba(scaler.transform([value for _, value in samples]))
        predictions = classify(probabilities, model.classes_, score, margin)
        votes = [Counter() for _ in actual]
        for (index, _), label in zip(samples, predictions):
            if label != "ABSTAIN":
                votes[index][label] += 1
        for index, counts in enumerate(votes):
            ranked = counts.most_common(2)
            if ranked:
                label, count = ranked[0]
                if count >= 2 and (len(ranked) == 1 or count > ranked[1][1]):
                    decisions[index] = label
    kept = decisions != "ABSTAIN"
    labels = sorted(set(actual) | set(decisions) | {"ABSTAIN"})
    known = expected != "BACKGROUND"
    sign_kept = kept & (decisions != "BACKGROUND")
    true_sign = sign_kept & known
    return {
        "clips": len(expected), "feature_coverage": float(valid.mean()),
        "accuracy_all_clips": float(np.mean(decisions == expected)),
        "macro_f1_all_clips": float(f1_score(expected, decisions, labels=sorted(set(actual)),
                                            average="macro", zero_division=0)),
        "known_clips": int(known.sum()),
        "known_accuracy_all_clips": float(np.mean(decisions[known] == expected[known])),
        "known_sign_coverage": float(np.mean(sign_kept[known])),
        "known_accuracy_when_accepted": float(np.mean(decisions[true_sign] == expected[true_sign])) if true_sign.any() else None,
        "out_of_vocabulary_clips": int((~known).sum()),
        "out_of_vocabulary_false_accepts": int((sign_kept & ~known).sum()),
        "labels": labels, "confusion": confusion_matrix(expected, decisions, labels=labels).tolist(),
    }


def run(args):
    with args.manifest.open(newline="") as file:
        rows = [(args.manifest.parent / row["file"], row["split"], row["label"], row["signer"])
                for row in csv.DictReader(file)]
    splits = {split: {signer for _, name, _, signer in rows if split == name}
              for split in ("train", "validation", "test")}
    if any(not signers for signers in splits.values()) or sum(map(len, splits.values())) != len(set.union(*splits.values())):
        raise ValueError("Train, validation and test must contain disjoint signer IDs")

    counts = Counter()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        loaded = list(pool.map(load_row, [(*row, args.cache) for row in rows], chunksize=1))

    for path, split, label, signer, frames in loaded:
        counts[f"{split}/{signer}/{label}"] += 1
        print(split, label, path.name, len(frames), flush=True)

    candidates = []
    for feature_mode in ("raw", "centered"):
        samples = {split: ([], []) for split in splits}
        for _, split, label, _, frames in loaded:
            vectors, labels = samples[split]
            if split != "train":
                vectors.append(variants(frames, feature_mode))
                labels.append(label)
                continue
            for variation in augment(frames):
                vector = sample(variation, feature_mode)
                if vector is not None:
                    vectors.append(vector)
                    labels.append(label)
        inputs, labels = samples["train"]
        scaler = StandardScaler().fit(inputs)
        scaler.scale_ = np.maximum(scaler.scale_, .05)
        model = LogisticRegression(C=.04, class_weight="balanced", max_iter=800)
        model.fit(scaler.transform(inputs), labels)
        required = {label for _, _, label, _ in rows}
        if required - set(model.classes_):
            raise ValueError("At least one class has no usable training samples")
        for score in (.40, .50, .60, .70, .80):
            for margin in (.15, .25):
                val = evaluate(*samples["validation"], model, scaler, score, margin)
                rank = (val["known_accuracy_all_clips"] - val["out_of_vocabulary_false_accepts"] /
                        max(val["out_of_vocabulary_clips"], 1), val["macro_f1_all_clips"], score, margin)
                candidates.append((rank, feature_mode, score, margin, val, model, scaler, samples))

    _, feature_mode, score, margin, val, model, scaler, samples = max(candidates, key=lambda candidate: candidate[0])
    report = {
        "dataset": args.dataset, "signer_groups": {split: sorted(groups) for split, groups in splits.items()},
        "counts": dict(counts), "augmented_train_examples": len(samples["train"][0]),
        "thresholds": [score, margin], "feature_mode": feature_mode, "validation": val,
        "test": evaluate(*samples["test"], model, scaler, score, margin),
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    args.model.write_text(json.dumps({
        "schema": "hands-temporal-v1", "dataset": args.dataset, "steps": STEPS, "featureMode": feature_mode,
        "labels": model.classes_.tolist(), "minScore": score, "minMargin": margin,
        "mean": scaler.mean_.round(8).tolist(), "scale": scaler.scale_.round(8).tolist(),
        "weights": model.coef_.round(8).tolist(), "bias": model.intercept_.round(8).tolist(),
    }, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--model", type=Path, default=Path("public/models/isl.json"))
    parser.add_argument("--report", type=Path, default=Path("docs/model-evaluation.json"))
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--cache", type=Path, help="Scratch directory for this exact manifest and archive version")
    run(parser.parse_args())
