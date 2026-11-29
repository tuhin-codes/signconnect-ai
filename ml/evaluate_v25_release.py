"""Evaluate the frozen browser model, strict arm, and the V2.4 baseline."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch

from benchmark_v24 import outcome
from evaluate_external import predict as baseline_predict
from reliability_v25 import LABELS, evaluate_scores, prediction, read, restore


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stress(candidate, rows):
    by_clip = []
    for row in rows:
        times, frames = row['times'], row['frames']
        current, last_hand, last_check, previous = None, 0, 0, 'ABSTAIN'
        accepted = []
        for index, time_ms in enumerate(times):
            present = bool(frames[index, 0] or frames[index, 64])
            if current is None:
                if not present:
                    continue
                current = index
                last_check = time_ms
            if present:
                last_hand = time_ms
            elapsed = time_ms-times[current]
            end = time_ms-last_hand >= 250 or elapsed >= 2500
            if elapsed < 450 or (not end and time_ms-last_check < 300):
                if end:
                    current, previous = None, 'ABSTAIN'
                continue
            sample = {**row,'times':times[current:index+1],'frames':frames[current:index+1]}
            score,distance = evaluate_scores(candidate,[sample])
            symbol = prediction(score,distance,candidate['parameters'])[0]
            repeat = symbol != 'ABSTAIN' and previous == symbol
            last_check,previous = time_ms,symbol
            if end or repeat:
                if symbol != 'ABSTAIN':
                    accepted.append({'time_ms':round(time_ms),'label':symbol})
                current,previous = None,'ABSTAIN'
        by_clip.append({'file':row['file'],'suggestions':accepted})
    return {'clips':len(by_clip),'clips_with_suggestions':sum(bool(item['suggestions']) for item in by_clip),
            'suggestion_count':sum(len(item['suggestions']) for item in by_clip),'by_clip':by_clip}


def report(rows, guesses):
    result=outcome(rows,np.array(guesses),LABELS)
    result['unsupported_abstention_rate'] = 1-result['unsupported_false_acceptance_rate'] if result['unsupported_total'] else None
    result['predictions']=[{'file':row['file'],'truth':row['label'],'prediction':label} for row,label in zip(rows,guesses)]
    return result


def run(args):
    torch.set_num_threads(2)
    lock=json.loads(args.lock.read_text())
    if (digest(args.final)!=lock['fresh_final_manifest_sha256'] or digest(args.model)!=lock['browser_sha256']
            or digest(args.strict)!=lock['stricter_sha256']):
        raise ValueError('The locked model or dataset identity changed')
    candidate = restore(json.loads(args.model.read_text()))
    strict = json.loads(args.strict.read_text())
    base = json.loads(args.baseline.read_text())
    amrita = read(args.amrita,args.amrita_cache,{'test'})
    final = read(args.final,args.final_cache,{'test'})
    include = read(args.include,args.include_cache,{'test'})
    result={'locked_hashes':lock,'release':{},'strict':{},'v24_baseline':{}}
    original=[row for row in amrita if row['scope']=='legacy']
    for key,rows in [('Amrita legacy',original),('Amrita expanded',amrita),('INCLUDE legacy',include),('INCLUDE fresh final',final)]:
        start=time.perf_counter()
        scores,distances=evaluate_scores(candidate,rows)
        predictions=prediction(scores,distances,candidate['parameters'])
        used_ms=(time.perf_counter()-start)*1000
        result['release'][key]=report(rows,predictions)
        result['release'][key]['batch_mean_feature_classifier_ms']=used_ms/len(rows)
        result['strict'][key]=report(rows,prediction(scores,distances,strict['parameters']))
        result['v24_baseline'][key]=report(rows,[baseline_predict(row['times'],row['frames'],base) for row in rows])
    result['research_model_size_bytes']=args.model.stat().st_size
    result['continuous_stress']=stress(candidate,read(args.islvt,args.islvt_cache,{'test'}))
    args.output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('lock','model','strict','baseline','amrita','amrita_cache','include','include_cache',
                 'final','final_cache','islvt','islvt_cache','output'):
        p.add_argument(name,type=Path)
    run(p.parse_args())
