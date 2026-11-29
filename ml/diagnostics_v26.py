"""Prototype-only validation and continuous-stream diagnostics without final-test tuning."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import torch

from data_v26 import LABELS,load_rows
from evaluate_v26 import load
from train_v26 import metrics,predict,raw_scores,restore


def prototype(model, rows):
    _,dist=raw_scores(model,rows)
    nearest=np.argsort(dist[:,1:],axis=1)[:,:2]+1
    indices=np.arange(len(rows))
    first=dist[indices,nearest[:,0]]
    second=dist[indices,nearest[:,1]]
    domains={key:np.array([r['dataset']==key for r in rows]) for key in sorted(set(r['dataset'] for r in rows))}
    y=np.array([LABELS.index(r['label']) for r in rows])
    with np.errstate(invalid='ignore'):
        gap=second-first
    def run(radius,margin):
        return np.where((first<=radius)&(gap>=margin),nearest[:,0],-1)
    def rank(radius,margin):
        guess=run(radius,margin)
        accuracy=[((guess==y)&(y>0)&m).sum()/max(1,((y>0)&m).sum()) for m in domains.values()]
        far=[((guess>0)&(y==0)&m).sum()/max(1,((y==0)&m).sum()) for m in domains.values()]
        return max(far)<=.05,min(accuracy),np.mean(accuracy),-max(far)
    radius,margin=max(itertools.product((.5,.75,1.,1.25,1.5,1.85,2.25,3.),
                                          (0,.08,.16,.3,.55)),key=lambda x:rank(*x))
    guesses=run(radius,margin)
    return {'radius':radius,'distance_gap':margin,'validation':{
        d:metrics([r for r,k in zip(rows,mask) if k],guesses[mask]) for d,mask in domains.items()}}


def stream(model,rows,temporal_consistency):
    results=[]
    for row in rows:
        t,x=row['times'],row['frames']
        start=None
        last_hand=last_check=0
        previous=-1
        suggestions=[]
        for idx,time in enumerate(t):
            active=bool(x[idx,0] or x[idx,64])
            if start is None:
                if not active:continue
                start=idx;last_check=time
            if active:last_hand=time
            elapsed=time-t[start]
            ended=time-last_hand>=250 or elapsed>=2500
            if elapsed<450 or (not ended and time-last_check<300):
                if ended:start=None;previous=-1
                continue
            score,dist=raw_scores(model,[{**row,'times':t[start:idx+1],'frames':x[start:idx+1]}])
            answer=int(predict(score,dist,model['policy'])[0])
            repeated=answer>0 and previous==answer
            last_check=time;previous=answer
            if repeated or ended:
                if answer>0 and (repeated or not temporal_consistency):
                    suggestions.append({'ms':round(float(time)),'label':LABELS[answer]})
                start=None;previous=-1
        results.append({'file':row['file'],'suggestions':suggestions})
    return {'clips':len(results),'clips_with_suggestions':sum(bool(r['suggestions']) for r in results),
            'suggestions':sum(len(r['suggestions']) for r in results),'by_clip':results}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('model','development','amrita_cache','include_cache','stress','stress_cache','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    torch.set_num_threads(2)
    model=restore(json.loads(args.model.read_text()))
    val=load_rows(args.development,{'amrita':args.amrita_cache,'include':args.include_cache},{'validation'})
    sentences=load(args.stress,args.stress_cache)
    args.output.write_text(json.dumps({'prototype_only':prototype(model,val),
        'single_terminal_window_allowed':stream(model,sentences,False),
        'two_window_agreement':stream(model,sentences,True)},indent=2)+'\n')
