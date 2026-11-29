"""Score frozen V2.6 models and keep development/regression/final panels distinct."""
import argparse
import csv
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch

from data_v26 import LABELS,map_label
import reliability_v25 as previous
from train_v26 import metrics,predict,raw_scores,restore


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(manifest,cache,test_only=False):
    with manifest.open(newline='') as f:
        rows=list(csv.DictReader(f))
    bucket=[]
    for row in rows:
        if test_only and row['split']!='test': continue
        p=Path(row['file'])
        with np.load(cache/p.parent/(p.name+'.npz'),allow_pickle=False) as d:
            record={**row,'times':d['times'],'frames':d['frames'],'label':map_label(row['label'])}
        bucket.append(record)
    return bucket


def describe(rows,guess,group_ci=False):
    guess=np.array(guess)
    ans=metrics(rows,guess)
    ans['predictions']=[{'file':r['file'],'group':r['group'],'label':r['label'],
      'prediction':LABELS[int(g)] if g>=0 else 'ABSTAIN'} for r,g in zip(rows,guess)]
    if group_ci:
        groups=sorted({r['group'] for r in rows})
        indices={g:np.array([i for i,r in enumerate(rows) if r['group']==g]) for g in groups}
        y=np.array([LABELS.index(r['label']) for r in rows])
        rng=np.random.default_rng(260)
        samples=[]
        for _ in range(2000):
            index=np.concatenate([indices[g] for g in rng.choice(groups,len(groups),replace=True)])
            target=y[index]; selected=guess[index]
            samples.append((((target>0)&(selected==target)).sum()/max(1,(target>0).sum()),
                            ((target==0)&(selected>0)).sum()/max(1,(target==0).sum())))
        ans['participant_bootstrap_95pct']={name:np.quantile(np.array(samples)[:,col],[.025,.975]).tolist()
                                          for col,name in enumerate(('known_accuracy','unsupported_false_acceptance'))}
        ans['participant_groups']=len(groups)
    return ans


def current(model,rows):
    logits,dist=raw_scores(model,rows)
    return predict(logits,dist,model['policy'])


def legacy(model,rows):
    score,dist=previous.evaluate_scores(model,rows)
    guess=previous.prediction(score,dist,model['parameters'])
    return [LABELS.index(label) if label in LABELS[1:] else -1 for label in guess]


def freeze(args):
    validation=json.loads(args.validation.read_text())
    chosen=validation['selected']
    candidate=args.validation.parent/(chosen+'.json')
    args.model.write_bytes(candidate.read_bytes())
    args.output.write_text(json.dumps({
        'selection':chosen,'model_sha256':checksum(args.model),
        'training_selection_sha256':checksum(args.validation),
        'final_manifest_sha256':checksum(args.final),
        'final_protocol':'Four known and six unsupported glosses for each of 15 published ISL500 participant groups. No final media or embeddings were used in training, calibration, decision thresholds, hybrid selection, or vocabulary selection.',
    },indent=2)+'\n')


def evaluate(args):
    torch.set_num_threads(2)
    lock=json.loads(args.lock.read_text())
    if checksum(args.model)!=lock['model_sha256'] or checksum(args.final)!=lock['final_manifest_sha256']:
        raise ValueError('Model or final membership differs from the frozen protocol')
    model=restore(json.loads(args.model.read_text()))
    baseline=previous.restore(json.loads(args.baseline.read_text()))
    final=load(args.final,args.final_cache)
    amrita=load(args.amrita,args.amrita_cache,test_only=True)
    old_inc=load(args.include_old,args.include_old_cache)
    last_inc=load(args.include_v25,args.include_v25_cache)
    scopes=[('Amrita legacy',[r for r in amrita if r['scope']=='legacy']),('Amrita expanded',amrita),
            ('INCLUDE legacy',old_inc),('INCLUDE V2.5 frozen',last_inc),('ISL500 fresh final',final)]
    report={'protocol':lock,'four_glosses':LABELS[1:],'current':{},'legacy_four_gloss_projection':{}}
    for name,rows in scopes:
        start=time.perf_counter()
        guess=current(model,rows)
        elapsed=time.perf_counter()-start
        report['current'][name]=describe(rows,guess,name=='ISL500 fresh final')
        report['current'][name]['batch_ms_per_clip_after_landmarks']=elapsed*1000/len(rows)
        report['legacy_four_gloss_projection'][name]=describe(rows,legacy(baseline,rows),name=='ISL500 fresh final')
    report['leave_one_dataset_out_frozen_checks']={}
    for key,panel in [('amrita-only',last_inc),('include-only',amrita)]:
        p=args.model_dir/f'{key}-distance-energy.json'
        candidate=restore(json.loads(p.read_text()))
        report['leave_one_dataset_out_frozen_checks'][key]=describe(panel,current(candidate,panel))
    report['model_bytes']=args.model.stat().st_size
    args.output.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='action',required=True)
    a=sub.add_parser('freeze')
    for name in ('validation','final','model','output'):a.add_argument(name,type=Path)
    a=sub.add_parser('evaluate')
    for name in ('lock','model','model_dir','baseline','final','final_cache','amrita','amrita_cache',
                 'include_old','include_old_cache','include_v25','include_v25_cache','output'):
        a.add_argument(name,type=Path)
    args=parser.parse_args()
    (freeze if args.action=='freeze' else evaluate)(args)
