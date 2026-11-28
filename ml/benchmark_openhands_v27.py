"""Benchmark the official open-vocabulary inventory on independently declared panels."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import time

import numpy as np
from scipy.special import softmax
import torch

from server.openhands import Engine, FPS, HEIGHT, WIDTH


def key(label):
    return re.sub('[^a-z0-9]', '', re.sub(r'^\d+\.', '', label).lower())


def frames(path, duration):
    # Offline panel media may have MP4 metadata at the end. Apply the same RGB geometry,
    # frame rate and duration bound as the service, using a seekable local input.
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-threads', '1', '-i', str(path), '-t', str(duration),
           '-filter_threads', '1', '-vf', f'fps={FPS},scale={WIDTH}:{HEIGHT}', '-an', '-threads', '1',
           '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1']
    raw = subprocess.check_output(cmd, timeout=60)
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH, 3)


def summary(records):
    from collections import defaultdict
    from sklearn.metrics import confusion_matrix, f1_score
    known = [r for r in records if r['expected'] is not None]
    unsupported = [r for r in records if r['expected'] is None]
    counts = defaultdict(lambda: {'total': 0, 'correct': 0})
    for r in known:
        stats = counts[r['expected']]
        stats['total'] += 1
        stats['correct'] += r['expected'] == r['prediction']
    labs = sorted({r['expected'] or 'UNSUPPORTED' for r in records} |
                  {r['prediction'] or 'ABSTAIN' for r in records})
    timing = np.array([r['latency_ms'] for r in records])
    return {'known': len(known), 'known_correct': sum(r['expected'] == r['prediction'] for r in known),
            'known_abstained': sum(r['prediction'] is None for r in known),
            'unsupported': len(unsupported), 'false_accepts': sum(r['prediction'] is not None for r in unsupported),
            'abstentions': sum(r['prediction'] is None for r in records), 'per_class': dict(counts),
            'macro_f1': f1_score([r['expected'] or 'UNSUPPORTED' for r in records],
                                 [r['prediction'] or 'ABSTAIN' for r in records],
                                 labels=sorted(counts), average='macro', zero_division=0) if counts else None,
            'axes': labs,
            'confusion': confusion_matrix([r['expected'] or 'UNSUPPORTED' for r in records],
                                          [r['prediction'] or 'ABSTAIN' for r in records], labels=labs).tolist(),
            'cpu_latency_ms': {'median': float(np.median(timing)), 'p95': float(np.quantile(timing, .95))}}


def run(args, engine_factory=Engine):
    torch.set_num_threads(2)
    engine = engine_factory(args.model)
    inventory = {key(label) for label in engine.labels}
    records = []
    try:
        for manifest, root in zip(args.manifest, args.media):
            with manifest.open(newline='') as f:
                rows = list(csv.DictReader(f))
            for r in rows:
                if args.fold and r['split'] != args.fold:
                    continue
                path = root / r['file']
                if args.split_root:
                    path = path.with_suffix('.mp4')
                observed = r.get('word') or r.get('actual') or r.get('source_gloss') or r.get('original_label')
                if not observed or observed == 'BACKGROUND':
                    base = re.sub(r'^\d+\.\s*', '', Path(r.get('member') or r['file']).parent.name)
                    observed = Path(r['file']).name.split('__')[0] if '__' in r['file'] else base
                if r.get('dataset') == 'bridge-isl':
                    observed = r['member'].split(':', 1)[1]
                official = key(observed)
                expected = official if official in inventory else None
                started = time.perf_counter()
                try:
                    raw = engine.logits(frames(path, 8))
                except subprocess.SubprocessError:
                    raw = None
                top = nxt = 0.
                candidate = None
                if raw is not None:
                    p = softmax(raw)
                    i, j = np.argsort(-p, kind='stable')[:2]
                    top, nxt = float(p[i]), float(p[j])
                    candidate = key(engine.labels[i])
                prediction = candidate if top >= args.score and top - nxt >= args.margin else None
                record = dict(file=r['file'], group=r.get('group'), observed=observed, expected=expected,
                              prediction=prediction, candidate=candidate, score=top, margin=top - nxt,
                              latency_ms=1000 * (time.perf_counter() - started))
                records.append(record)
                print(r['file'], expected, candidate, round(top, 3), prediction, flush=True)
    finally:
        engine.close()
    args.report.write_text(json.dumps({'policy': {'score': args.score, 'margin': args.margin},
                                      'summary': summary(records), 'records': records}, indent=2) + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('model', type=Path)
    p.add_argument('report', type=Path)
    p.add_argument('--manifest', type=Path, nargs='+', required=True)
    p.add_argument('--media', type=Path, nargs='+', required=True)
    p.add_argument('--fold')
    p.add_argument('--split-root', action='store_true')
    p.add_argument('--score', type=float, default=.85)
    p.add_argument('--margin', type=float, default=.25)
    args = p.parse_args()
    if len(args.manifest) != len(args.media):
        p.error('Each manifest requires a corresponding media directory')
    run(args)
