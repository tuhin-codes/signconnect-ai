"""Diagnostic zero/few-label evaluation of AI4Bharat's INCLUDE transformer."""
import argparse
import csv
import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import cv2
import mediapipe as mp
import numpy as np

from benchmark_v24 import decisions, operating_point, outcome

KNOWN = {'hello': 'HELLO', 'night': 'NIGHT', 'thankyou': 'THANKS', 'today': 'TODAY'}
TYPES = np.array(['BACKGROUND', *KNOWN.values()])


def keypoints(item):
    root, row, cache = item
    relative = Path(row['file'])
    output = cache / relative.parent / (relative.name + '.npy')
    if output.is_file():
        return np.load(output, allow_pickle=False)
    cv2.setNumThreads(1)
    data = []
    capture = cv2.VideoCapture(str(root / relative), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    try:
        with mp.solutions.hands.Hands(max_num_hands=2) as detector, mp.solutions.pose.Pose() as body:
            while len(data) < 169:
                ok, image = capture.read()
                if not ok:
                    break
                height, width = image.shape[:2]
                if max(width, height) > 480:
                    factor = 480 / max(width, height)
                    image = cv2.resize(image, (round(width*factor), round(height*factor)))
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                pose = body.process(rgb).pose_landmarks
                hands = detector.process(rgb).multi_hand_landmarks or []
                xy_pose = np.array([(p.x, p.y) for p in pose.landmark[:25]]) if pose else np.full((25, 2), np.nan)
                xy_hands = [np.array([(p.x, p.y) for p in hand.landmark]) for hand in hands]
                padded = np.full((2, 21, 2), np.nan)
                if len(xy_hands) == 1 and pose is not None:
                    fitted = np.argmin(np.linalg.norm(xy_pose[15:17] - xy_hands[0][0], axis=1))
                    padded[fitted] = xy_hands[0]
                else:
                    for index, hand in enumerate(xy_hands[:2]):
                        padded[index] = hand
                data.append(np.concatenate((xy_pose, *padded)))
    finally:
        capture.release()
    raw = np.asarray(data).reshape(-1, 134)
    for column in raw.T:
        present = np.flatnonzero(np.isfinite(column))
        column[:] = np.interp(np.arange(len(column)), present, column[present]) if len(present) else 0
    raw *= np.tile([1920, 1080], 67)
    clip = np.pad(raw.astype(np.float32), ((0, 169-len(raw)), (0, 0)))
    output.parent.mkdir(parents=True, exist_ok=True)
    np.save(output, clip, allow_pickle=False)
    return clip


def read_model(repository, weights):
    import torch
    import transformers
    from transformers.models.bert.modeling_bert import BertLayer

    # The pinned upstream implementation uses an older top-level alias.
    transformers.BertLayer = BertLayer
    spec = importlib.util.spec_from_file_location('include_transformer', repository / 'models/transformer.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = SimpleNamespace(
        input_size=134, hidden_size=256, max_position_embeddings=256, layer_norm_eps=1e-12,
        hidden_dropout_prob=.1, num_hidden_layers=2,
        model_config=transformers.BertConfig(hidden_size=256, num_attention_heads=4, num_hidden_layers=2),
    )
    model = module.Transformer(config, n_classes=263).eval()
    # Checkpoint also contains optimizer metadata with only NumPy scalar types.
    with torch.serialization.safe_globals([np.core.multiarray.scalar, np.dtype, np.dtypes.Float64DType, np.dtypes.Float32DType]):
        state = torch.load(weights, weights_only=True, map_location='cpu')
    model.load_state_dict(state['model'], strict=True)
    return model


def run(args):
    with args.manifest.open(newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['split'] != 'train']
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        clips = list(executor.map(keypoints, [(args.manifest.parent, row, args.cache) for row in rows], chunksize=2))
    import torch
    from scipy.special import softmax

    torch.set_num_threads(2)
    torch.manual_seed(24)
    model = read_model(args.include_repo, args.weights)
    labels = json.loads((args.include_repo / 'label_maps/label_map_include.json').read_text())
    supported = np.array([labels[label] for label in KNOWN])
    other = np.setdiff1d(np.arange(263), supported)
    result = []
    top_labels = []
    mapping = {labels[key]: name for key, name in KNOWN.items()}
    with torch.inference_mode():
        for clip in clips:
            tensor = torch.from_numpy(clip).unsqueeze(0)
            # The upstream forward pass has functional dropout even in eval mode.
            logits = torch.stack([model(tensor)[0] for _ in range(5)]).mean(dim=0)
            probabilities = logits.softmax(dim=0).numpy()
            top_labels.append(mapping.get(int(logits.argmax()), 'ABSTAIN'))
            result.append([probabilities[other].sum(), *probabilities[supported]])
    scores = np.asarray(result)
    val = [index for index, row in enumerate(rows) if row['split'] == 'validation'
           and (row['label'] in TYPES)]
    _, score, margin, temperature, validation = operating_point([rows[index] for index in val], scores[val], TYPES)
    predicted = decisions(softmax(np.log(np.maximum(scores, 1e-9))/temperature, axis=1), TYPES, score, margin)
    heldout = [i for i, row in enumerate(rows) if row['split'] == 'test' and row['scope'] == 'legacy']
    overlap = [i for i in heldout if rows[i]['label'] in TYPES]
    report = {
        'included_glosses': list(KNOWN.values()), 'other_classes': 'BACKGROUND',
        'validation': validation, 'threshold': score, 'margin': margin, 'temperature': temperature,
        'raw_top1_shared_glosses_and_unknown': outcome([rows[i] for i in overlap], np.asarray(top_labels)[overlap], TYPES),
        'test_shared_glosses_and_unknown': outcome([rows[i] for i in overlap], predicted[overlap], TYPES),
        'test_all_eight_glosses': outcome([rows[i] for i in heldout], predicted[heldout],
                                        ['BACKGROUND', 'HELLO', 'NIGHT', 'SORRY', 'STOP', 'STUDY', 'THANKS', 'TODAY', 'WELCOME']),
    }
    args.report.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('include_repo', type=Path)
    parser.add_argument('weights', type=Path)
    parser.add_argument('cache', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('--jobs', type=int, default=2)
    run(parser.parse_args())
