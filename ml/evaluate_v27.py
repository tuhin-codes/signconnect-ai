"""Fit frozen-video probes on development only, then evaluate immutable research panels."""
import argparse
import csv
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.special import logsumexp
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import torch

from data_v26 import LABELS, load_rows
from evaluate_v26 import describe, load
from features_v24 import vector
from train_v26 import calibrate, predict, raw_scores, restore
import train_v27 as variants


def content_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def video_features(rows, caches):
    result = np.full((len(rows), 512), np.nan, dtype=np.float32)
    for index, row in enumerate(rows):
        path = Path(row['file'])
        feat = caches.get(row['dataset'], caches.get('fallback'))
        file = feat / path.parent / (path.name + '.npy') if feat else None
        if file and file.is_file():
            result[index] = np.load(file, allow_pickle=False)
    return result


def fit_head(x, rows):
    valid = np.isfinite(x).all(axis=1)
    labels = np.array([LABELS.index(row['label']) for row in rows])
    scale = StandardScaler().fit(x[valid])
    fit = LogisticRegression(C=.025, class_weight='balanced', max_iter=650).fit(scale.transform(x[valid]), labels[valid])
    if len(fit.classes_) != len(LABELS):
        raise ValueError('Training data must cover all classes')
    standardized = scale.transform(x[valid])
    centers = np.stack([standardized[labels[valid] == slot].mean(axis=0) for slot in range(len(LABELS))])
    spread = np.maximum(standardized.std(axis=0), .7)
    return dict(mean=scale.mean_, scale=scale.scale_, W=fit.coef_, bias=fit.intercept_, centers=centers, spread=spread)


def head_scores(head, x):
    valid = np.isfinite(x).all(axis=1)
    logits = np.full((len(x), len(LABELS)), -1e6)
    distances = np.full_like(logits, np.inf)
    x = (x[valid] - head['mean']) / head['scale']
    logits[valid] = x @ head['W'].T + head['bias']
    distances[valid] = np.sqrt(np.square((x[:, None, :] - head['centers']) / head['spread']).mean(axis=2))
    return logits, distances


def combine(landmark, video):
    a, ad = landmark
    b, bd = video
    valid = (a.max(axis=1) > -1e5) & (b.max(axis=1) > -1e5)
    left = a - logsumexp(a, axis=1, keepdims=True)
    right = b - logsumexp(b, axis=1, keepdims=True)
    return np.where(valid[:, None], (left + right) / 2, -1e6), np.maximum(ad, bd)


def holistic_features(rows, cache, modality):
    dim = 13 * {'hand': 68, 'pose': 95, 'face': 146}[modality]
    results = np.full((len(rows), dim), np.nan)
    for i, row in enumerate(rows):
        path = Path(row['file'])
        with np.load(cache / path.parent / (path.name + '.npz'), allow_pickle=False) as data:
            x = vector(data['times'], data['frames'], 'temporal', modality)
        if x is not None:
            results[i] = x
    return results


def curve(method, panel, model_scores, policy):
    rows, scores = panel, model_scores
    for confidence in sorted({*np.linspace(.0, 1, 101), policy['score']}):
        inference = predict(*scores, {**policy, 'score': confidence})
        from train_v26 import metrics
        m = metrics(rows, inference)
        yield {'method': method, 'threshold': confidence, 'known_correct': m['known_correct'],
               'known_total': m['known_total'], 'false_accepts': m['unsupported_false_accepts'],
               'unsupported_total': m['unsupported_total'], 'known_abstained': m['known_abstained']}


def run(args):
    torch.set_num_threads(2)
    caches = {'amrita': args.amrita, 'include': args.include}
    data = load_rows(args.development, caches, {'train', 'validation'})
    train = [row for row in data if row['split'] == 'train']
    val = [row for row in data if row['split'] == 'validation']
    model_dir = args.weights
    variant_specs = {name: variants.restore(Path(path)) for name, path in (item.split('=', 1) for item in args.variant)}
    inherited = restore(json.loads(args.baseline.read_text()))
    video_caches = {'amrita': args.amrita_video, 'include': args.include_video, 'isl500': args.isl500_video}
    head = fit_head(video_features(train, video_caches), train)
    heads = model_dir / 'mc3-linear-v27.json'
    heads.write_text(json.dumps({key: value.tolist() for key, value in head.items()}, separators=(',', ':')) + '\n')
    video = lambda rows: head_scores(head, video_features(rows, video_caches))
    fused = lambda rows: combine(raw_scores(inherited, rows), video(rows))
    val_info = {}
    policy = {}
    for name, method in [('mc3-frozen', video), ('v26-mc3-fusion', fused)]:
        rank, policy[name], val_info[name] = calibrate(None, val, 'distance-energy', lambda _, rows: method(rows))
    # Record all selections before opening the final panel data.
    saved = {'video_policies': policy, 'video_validation': val_info,
             'checkpoint_sha256': {'baseline': content_hash(args.baseline), 'video_head': content_hash(heads),
                                   **{item.split('=', 1)[0]: content_hash(Path(item.split('=', 1)[1])) for item in args.variant}},
             'manifests': {str(path.name): content_hash(path) for path in [args.development, *args.panel]}}
    (args.output / 'freeze-v27.json').write_text(json.dumps(saved, indent=2) + '\n')

    panels = {}
    for manifest, cache, source in zip(args.panel, args.panel_cache, args.source):
        rows = load(manifest, cache, test_only=source == 'amrita')
        panels[manifest.stem] = [{**r, 'dataset': source} for r in rows]
    report = {'protocol': saved, 'panels': {}, 'amrita_ablation': {}}
    curves = []
    for name, rows in panels.items():
        panel = report['panels'].setdefault(name, {})
        functions = {
            'v26-browser-model': (lambda values: raw_scores(inherited, values), inherited['policy']),
            **{key: (lambda values, m=model: variants.scores(m, values), model['policy'])
               for key, model in variant_specs.items()},
        }
        if rows[0]['dataset'] in ('amrita', 'isl500'):
            functions.update({'mc3-frozen': (video, policy['mc3-frozen']),
                              'v26-mc3-fusion': (fused, policy['v26-mc3-fusion'])})
        for method, (function, rule) in functions.items():
            start = time.perf_counter()
            calculated = function(rows)
            latency = (time.perf_counter() - start) * 1000 / len(rows)
            panel[method] = describe(rows, predict(*calculated, rule), rows[0]['dataset'] == 'isl500')
            panel[method]['batch_ms_per_clip_after_feature_extraction'] = latency
            if rows[0]['dataset'] == 'isl500':
                curves.extend(curve(method, rows, calculated, rule))

    source = 'amrita'
    subset = lambda rows: [r for r in rows if r['dataset'] == source]
    test = next(rows for rows in panels.values() if rows[0]['dataset'] == source)
    for modality in ('hand', 'pose', 'face'):
        head_local = fit_head(holistic_features(subset(train), args.holistic, modality), subset(train))
        fn = lambda _, rows: head_scores(head_local, holistic_features(rows, args.holistic, modality))
        _, rule, calibration = calibrate(None, subset(val), 'distance-energy', fn)
        report['amrita_ablation'][modality] = {'amrita_validation': calibration, 'policy': rule,
                                             'amrita_regression': describe(test, predict(*fn(None, test), rule))}
    (args.output / 'evaluation-v27.json').write_text(json.dumps(report, indent=2) + '\n')
    with (args.output / 'operating-curve-v27.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(curves[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(curves)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('development', 'baseline', 'amrita', 'include', 'holistic', 'amrita_video', 'include_video',
                 'isl500_video', 'weights', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--panel', type=Path, nargs='+', required=True)
    parser.add_argument('--panel-cache', type=Path, nargs='+', required=True)
    parser.add_argument('--source', nargs='+', required=True)
    parser.add_argument('--variant', nargs='+', required=True)
    args = parser.parse_args()
    run(args)
