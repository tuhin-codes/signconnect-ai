"""Score the frozen release model on cross-source clips and continuous stress videos."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax

from benchmark_v24 import decisions, outcome
from features_v24 import vector


def predict(times, frames, model):
    features = vector(times, frames, model['representation'], 'hand', anchor_weight=model['anchor'])
    if features is None:
        return 'ABSTAIN'
    value = (features - model['mean']) / np.asarray(model['scale'])
    for index, layer in enumerate(model['layers']):
        value = np.asarray(layer['weights']) @ value + layer['bias']
        if index + 1 < len(model['layers']):
            value = np.maximum(0, value)
    scores = softmax(value / model['temperature'])
    return decisions(scores[np.newaxis], np.asarray(model['labels']), model['threshold'], model['margin'])[0]


def read(manifest, cache):
    with manifest.open(newline='') as stream:
        for row in csv.DictReader(stream):
            path = Path(row['file'])
            with np.load(cache / path.parent / (path.name+'.npz'), allow_pickle=False) as archive:
                yield row, archive['times'], archive['frames']


def stream_results(times, frames, model):
    first = None
    last_hand = last_check = 0
    previous = 'ABSTAIN'
    suggestions = []
    for index, time in enumerate(times):
        present = bool(frames[index, 0] or frames[index, 64])
        if first is None:
            if not present:
                continue
            first = index
            last_check = time
        if present:
            last_hand = time
        elapsed = time-times[first]
        ended = time-last_hand >= 250 or elapsed >= 2500
        if elapsed < 450 or (not ended and time-last_check < 300):
            if ended:
                first, previous = None, 'ABSTAIN'
            continue
        label = predict(times[first:index+1], frames[first:index+1], model)
        repeated = label != 'ABSTAIN' and label == previous
        last_check, previous = time, label
        if ended or repeated:
            if label != 'ABSTAIN':
                suggestions.append({'milliseconds': round(time), 'suggestion': label})
            first, previous = None, 'ABSTAIN'
    return suggestions


def main(args):
    model = json.loads(args.model.read_text())
    report = {}
    if args.include and args.include_cache:
        examples = list(read(args.include, args.include_cache))
        predictions = [predict(times, frames, model) for _, times, frames in examples]
        report['include_axis'] = outcome([row for row, _, _ in examples], np.asarray(predictions), model['labels'])
        report['include_predictions'] = [{'file': row['file'], 'label': row['label'], 'prediction': label}
                                         for (row, _, _), label in zip(examples, predictions)]
    if args.islvt and args.islvt_cache:
        stress = [{'file': row['file'], 'suggestions': stream_results(times, frames, model)}
                  for row, times, frames in read(args.islvt, args.islvt_cache)]
        report['islvt_continuous_stress'] = {
            'clips': len(stress), 'clips_with_suggestions': sum(bool(item['suggestions']) for item in stress),
            'suggestion_count': sum(len(item['suggestions']) for item in stress),
            'per_clip': stress,
        }
    args.report.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--include', type=Path)
    parser.add_argument('--include-cache', type=Path)
    parser.add_argument('--islvt', type=Path)
    parser.add_argument('--islvt-cache', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    main(parser.parse_args())
