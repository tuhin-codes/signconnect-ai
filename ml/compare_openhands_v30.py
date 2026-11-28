"""Score a fixed consensus rule on matching OpenHands benchmark artifacts."""
import argparse
import json
from pathlib import Path

from benchmark_openhands_v27 import summary


def consensus(first, second):
    reports = [json.loads(path.read_text())['records'] for path in (first, second)]
    paired = list(zip(*reports, strict=True))
    records = []
    for left, right in paired:
        if (left['file'], left['expected']) != (right['file'], right['expected']):
            raise ValueError('Models must be evaluated on matching panel records')
        prediction = left['prediction'] if left['prediction'] == right['prediction'] else None
        records.append({**left, 'prediction': prediction,
                        'latency_ms': left['latency_ms'] + right['latency_ms']})
    return {'policy': 'Both independent heads must accept the same label',
            'summary': summary(records), 'records': records}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('lstm', 'bert', 'report'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = consensus(args.lstm, args.bert)
    args.report.write_text(json.dumps(result, indent=2) + '\n')
