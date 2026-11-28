"""Select architecture and operating point with calibration groups; open holdout once."""
import argparse
import csv
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.special import softmax
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from features_v24 import vector

KINDS = [
    ('hand', 'pooled', 'linear'), ('hand', 'temporal', 'linear'),
    ('hand', 'temporal', 'mlp'), ('hand', 'temporal', 'rbf'),
    ('holistic-hand', 'temporal', 'linear'), ('pose', 'temporal', 'linear'),
    ('face', 'temporal', 'linear'),
]
AUGMENT = [(0, 0), (.06, -.06), (.12, 0), (0, -.12), (-.10, 0), (0, .10)]


def load(manifest, hands, holistic):
    with manifest.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    groups = {split: {row['group'] for row in rows if row['split'] == split}
              for split in ('train', 'validation', 'test')}
    if sum(map(len, groups.values())) != len(set.union(*groups.values())):
        raise ValueError('Recording cohort overlap')
    for row in rows:
        relative = Path(row['file'])
        local = {}
        for kind, cache in [('hand', hands), ('holistic', holistic)]:
            if cache:
                with np.load(cache / relative.parent / (relative.name + '.npz'), allow_pickle=False) as sample:
                    local[kind] = sample['times'], sample['frames']
        row['features'] = local
    return rows, groups


def feature(row, modality, representation, jitter=(0, 0), anchor=1):
    source = 'hand' if modality == 'hand' else 'holistic'
    subset = 'hand' if modality == 'holistic-hand' else modality
    return vector(*row['features'][source], representation, subset, jitter, anchor)


def train(rows, modality, representation, architecture, anchor):
    vectors, labels = [], []
    for row in rows:
        for jitter in AUGMENT:
            sample = feature(row, modality, representation, jitter, anchor)
            if sample is not None:
                vectors.append(sample)
                labels.append(row['label'])
    scaler = StandardScaler().fit(vectors)
    scaler.scale_ = np.maximum(scaler.scale_, .18)
    transform = scaler.transform(vectors)
    if architecture == 'linear':
        model = LogisticRegression(C=.04, class_weight='balanced', max_iter=850)
        model.fit(transform, labels)
    elif architecture == 'mlp':
        model = MLPClassifier(hidden_layer_sizes=(32,), activation='relu', random_state=24,
                              alpha=.12, max_iter=400, learning_rate_init=.003)
        label_count = Counter(labels)
        weights = [len(labels)/(len(label_count)*label_count[label]) for label in labels]
        model.fit(transform, labels, sample_weight=weights)
    else:
        # An RBF kernel over the temporal vector is a nonlinear baseline.
        model = SVC(C=3, gamma='scale', probability=True, random_state=24, class_weight='balanced')
        model.fit(transform, labels)
    return scaler, model


def probabilities(rows, scaler, model, modality, representation, architecture, anchor, temperature):
    features, elapsed = [], []
    for row in rows:
        start = time.perf_counter()
        vec = feature(row, modality, representation, anchor=anchor)
        if vec is None:
            features.append(np.zeros(len(model.classes_)))
        else:
            normalized = scaler.transform([vec])
            if architecture == 'linear':
                probabilities = softmax(model.decision_function(normalized)[0]/temperature)
            else:
                probabilities = softmax(np.log(np.maximum(model.predict_proba(normalized)[0], 1e-9))/temperature)
            features.append(probabilities)
        elapsed.append((time.perf_counter()-start)*1000)
    return np.asarray(features), {
        'p50_ms': float(np.percentile(elapsed, 50)), 'p95_ms': float(np.percentile(elapsed, 95)),
    }


def decisions(scores, labels, score, margin):
    best = np.argsort(scores, axis=1, kind='stable')[:, -2:]
    indices = np.arange(len(scores))
    top = scores[indices, best[:, 1]]
    gap = top-scores[indices, best[:, 0]]
    label = labels[best[:, 1]]
    return np.where((top >= score) & (gap >= margin) & (label != 'BACKGROUND'), label, 'ABSTAIN')


def outcome(rows, predictions, classes):
    expected = np.array([row['label'] for row in rows])
    known = expected != 'BACKGROUND'
    accepted = predictions != 'ABSTAIN'
    known_total, unsupported_total = int(known.sum()), int((~known).sum())
    correct = int((predictions == expected).sum())
    unsupported_false = int((~known & accepted).sum())
    axes = sorted(set(classes)) + ['ABSTAIN']
    by_label = {label: {'correct': int(((expected == label) & (predictions == label)).sum()),
                        'total': int((expected == label).sum())} for label in classes if label != 'BACKGROUND'}
    for counts in by_label.values():
        counts['recall'] = counts['correct']/counts['total'] if counts['total'] else None
    return {
        'known_total': known_total, 'known_correct': correct,
        'known_accuracy': correct/known_total if known_total else None,
        'known_abstentions': int((known & ~accepted).sum()),
        'known_abstention_rate': float((known & ~accepted).sum()/known_total) if known_total else None,
        'known_macro_f1': float(f1_score(expected, predictions, average='macro',
                                         labels=[label for label, value in by_label.items() if value['total']],
                                         zero_division=0)) if known_total else None,
        'unsupported_total': unsupported_total, 'unsupported_false_accepts': unsupported_false,
        'unsupported_false_acceptance_rate': unsupported_false/unsupported_total if unsupported_total else None,
        'per_class': by_label, 'confusion_labels': axes,
        'confusion': confusion_matrix(expected, predictions, labels=axes).tolist(),
    }


def operating_point(validation, probs, classes):
    targets = np.array([row['label'] for row in validation])
    lookup = {label: i for i, label in enumerate(classes)}
    valid = probs.sum(axis=1) > 0
    indices = np.array([lookup[label] for label in targets])
    options = []
    for temperature in (.65, .85, 1, 1.25, 1.6):
        adjusted = np.zeros_like(probs)
        adjusted[valid] = softmax(np.log(np.maximum(probs[valid], 1e-9))/temperature, axis=1)
        loss = -np.log(np.maximum(adjusted[np.arange(len(adjusted)), indices][valid], 1e-9)).mean()
        options.append((loss, temperature, adjusted))
    _, temperature, adjusted = min(options, key=lambda row: row[0])
    options = []
    for score in np.linspace(.25, .95, 15):
        for margin in (.04, .10, .16, .24, .32):
            result = outcome(validation, decisions(adjusted, classes, score, margin), classes)
            far = result['unsupported_false_acceptance_rate']
            accuracy = result['known_accuracy']
            rank = (far <= .05, accuracy if far <= .05 else -far,
                    result['known_macro_f1'], -far, score, margin)
            options.append((rank, float(score), margin, result))
    rank, score, margin, result = max(options, key=lambda row: row[0])
    return rank, score, margin, temperature, result


def export(scaler, model, architecture, representation, threshold, anchor):
    _, score, margin, temperature, _ = threshold
    value = {
        'schema': 'isl-temporal-v2', 'labels': model.classes_.tolist(),
        'architecture': architecture, 'representation': representation,
        'mean': scaler.mean_.tolist(), 'scale': scaler.scale_.tolist(), 'anchor': anchor,
        'threshold': score, 'margin': margin, 'temperature': temperature,
    }
    if architecture == 'linear':
        value['layers'] = [{'weights': model.coef_.tolist(), 'bias': model.intercept_.tolist()}]
    else:
        value['layers'] = [{'weights': weights.T.tolist(), 'bias': bias.tolist()}
                           for weights, bias in zip(model.coefs_, model.intercepts_)]
    return value


def run(args):
    rows, groups = load(args.manifest, args.hands, args.holistic)
    partitions = {split: [row for row in rows if row['split'] == split] for split in groups}
    train_rows, validation = partitions['train'], partitions['validation']
    candidates, deployable = [], []
    for modality, representation, architecture in KINDS:
        if modality != 'hand' and not args.holistic:
            continue
        for anchor in ((0, .35) if modality == 'hand' and representation == 'temporal' else (.35,)):
            scaler, model = train(train_rows, modality, representation, architecture, anchor)
            scores, timing = probabilities(validation, scaler, model, modality, representation, architecture, anchor, 1)
            calibration = operating_point(validation, scores, model.classes_)
            item = dict(modality=modality, representation=representation, architecture=architecture, anchor=anchor,
                        score=calibration[1], margin=calibration[2], temperature=calibration[3],
                        validation=calibration[4], latency=timing)
            print(modality, representation, architecture, anchor, calibration[0], flush=True)
            candidates.append(item)
            if modality == 'hand' and architecture != 'rbf':
                deployable.append((calibration[0], item, scaler, model, calibration))
    _, choice, scaler, model, calibration = max(deployable, key=lambda values: values[0])
    output = export(scaler, model, choice['architecture'], choice['representation'], calibration, choice['anchor'])
    stats = dict(
        provenance='Amrita SLR v1 DOI 10.17632/dtg9s785v8.1',
        counts={split: dict(Counter(row['label'] for row in group)) for split, group in partitions.items()},
        groups={split: sorted(keys) for split, keys in groups.items()},
        model_selection='Calibration only. Held-out cohorts never used to fit weights or choose thresholds.',
        candidates=candidates, selected=choice,
    )
    if not args.validation_only:
        heldout = partitions['test']
        scores, latency = probabilities(heldout, scaler, model, 'hand', choice['representation'],
                                        choice['architecture'], choice['anchor'], calibration[3])
        predictions = decisions(scores, model.classes_, calibration[1], calibration[2])
        stats['holdout'] = outcome(heldout, predictions, model.classes_)
        stats['latency'] = latency
        for scope in ('legacy', 'novel-gloss'):
            ids = [index for index, row in enumerate(heldout) if row['scope'] == scope]
            stats[scope] = outcome([heldout[index] for index in ids], predictions[ids], model.classes_)
    args.model.write_text(json.dumps(output, separators=(',', ':'))+'\n')
    args.report.write_text(json.dumps(stats, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('hands', type=Path)
    parser.add_argument('--holistic', type=Path)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--validation-only', action='store_true')
    run(parser.parse_args())
