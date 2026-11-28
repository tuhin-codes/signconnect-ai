"""Lock browser architecture and a stricter operating point using validation only."""
import argparse
import hashlib
import json
from pathlib import Path

from reliability_v25 import calibrate, evaluate_scores, read, restore


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args):
    selection = json.loads(args.selection.read_text())
    candidate = selection['chosen_overall']
    if candidate != 'bilstm-attention':
        raise ValueError('Update the browser adapter before locking a different architecture')
    artifact = args.selection.parent / (candidate+'.json')
    if sha(artifact) != sha(args.browser):
        raise ValueError('Browser weights differ from selected candidate')
    rows = read(args.manifest,args.cache,{'validation'})
    model = restore(json.loads(artifact.read_text()))
    logits,distance = evaluate_scores(model,rows)
    _, parameters, metrics = calibrate(logits,distance,rows,True,target_far=0)
    stricter = {**json.loads(artifact.read_text()), 'parameters':parameters}
    args.strict.write_text(json.dumps(stricter,separators=(',',':'))+'\n')
    args.output.write_text(json.dumps({
        'release_candidate':candidate,
        'browser_sha256':sha(args.browser),
        'stricter_sha256':sha(args.strict),
        'calibration_only_stricter':metrics,
        'fresh_final_manifest_sha256':sha(args.final),
        'prior_partitions': ['Amrita train only for fits','Amrita validation only for selection and thresholds'],
        'test_policy': 'Do not change or select models, classes, thresholds or clip membership using either final result.',
    },indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('manifest','cache','selection','browser','strict','final','output'):
        p.add_argument(name,type=Path)
    run(p.parse_args())
