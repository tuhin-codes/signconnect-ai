"""Multi-domain, matched-vocabulary training and validation. No final data access."""
import argparse
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from scipy.special import logsumexp, softmax
from torch import nn

from data_v26 import LABELS, load_rows
from features_v24 import vector
from reliability_v25 import SequenceModel, flip

N_LABELS = len(LABELS)
AUGMENTS = ((0.,0.,False,0),(0.08,-.06,False,0),(-.06,0.,False,0),(0.,0.,True,0),
            (.04,-.04,True,1),(0.,0.,False,1),(0.,.04,False,2),(0.,0.,True,2))


def encode(row, anchor, jitter=(0.,0.), mirror=False, distort=0):
    t,x=row['times'],row['frames']
    if mirror:
        x=flip(x)
    if distort:
        x=x.copy()
        # Geometry perturbations are training-only proxies, not alternate sign recordings.
        for offset in (0,64):
            if distort==1:
                first=x[:,offset+1:offset+64:3].copy()
                second=x[:,offset+2:offset+64:3].copy()
                x[:,offset+1:offset+64:3]=.92*first-.15*second
                x[:,offset+2:offset+64:3]=.17*first+.97*second
            if distort==2:
                x[:,offset+1:offset+64:3]*=.78
                x[:,offset+2:offset+64:3]*=.9
        if distort==2 and len(t)>10:
            indices=np.r_[np.arange(0,len(t)-1,2),len(t)-1]
            t,x=t[indices]*.84,x[indices]
    return vector(t,x,'temporal','hand',jitter=jitter,anchor_weight=anchor)


def stack(rows, anchor, augment=False):
    seq, pooled, refs=[],[],[]
    for idx,row in enumerate(rows):
        variants=AUGMENTS if augment else AUGMENTS[:1]
        for a,b,mirror,distort in variants:
            v=encode(row,anchor,(a,b),mirror,distort)
            if v is not None:
                seq.append(v[:680].reshape(10,68))
                pooled.append(v[-204:])
                refs.append(idx)
    return np.asarray(seq,dtype=np.float32),np.asarray(pooled,dtype=np.float32),np.asarray(refs,dtype=int)


def arch():
    net=SequenceModel('bilstm-attention')
    net.head[1]=nn.Linear(96,N_LABELS)
    return net


def initialize(path):
    net=arch()
    if path:
        previous=json.loads(path.read_text())
        keys=[0,1,2,6,7]
        state={k:torch.tensor(v) for k,v in previous['state'].items()}
        for key in ('head.1.weight','head.1.bias'):
            state[key]=state[key][keys]
        net.load_state_dict(state)
    return net


def train(rows, anchor, augment, balance, initial, hard):
    torch.manual_seed(260)
    x,p,ref=stack(rows,anchor,augment)
    mean=x.reshape(-1,68).mean(axis=0)
    scale=np.maximum(x.reshape(-1,68).std(axis=0),.15)
    net=initialize(initial)
    labels=np.array([LABELS.index(row['label']) for row in rows])
    if set(labels)!=set(range(N_LABELS)):
        raise ValueError('Training fold lacks a required gloss')
    y=labels[ref]
    keys=[(rows[i]['dataset'] if balance else '_',y[j]) for j,i in enumerate(ref)]
    counts=Counter(keys)
    weights=torch.tensor([1/counts[key] for key in keys],dtype=torch.float32)
    weights/=weights.mean()
    inputs,targets=torch.from_numpy((x-mean)/scale),torch.from_numpy(y)
    criterion=nn.CrossEntropyLoss(reduction='none',label_smoothing=.04)
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0018 if initial else .0025,weight_decay=.04)
    rand=torch.Generator().manual_seed(261)
    net.train()
    for epoch in range(36):
        if hard and epoch==21:
            net.eval()
            with torch.no_grad():
                q=net(inputs).softmax(dim=1)[:,1:].max(dim=1).values
            unknown=targets==0
            cutoff=torch.quantile(q[unknown],.65)
            weights[unknown & (q>=cutoff)]*=1.8
            net.train()
        for batch in torch.randperm(len(y),generator=rand).split(64):
            optimizer.zero_grad(set_to_none=True)
            (criterion(net(inputs[batch]),targets[batch])*weights[batch]).mean().backward()
            nn.utils.clip_grad_norm_(net.parameters(),2)
            optimizer.step()
    net.eval()
    _,o,idx=stack(rows,anchor)
    profile_scale=np.maximum(o.std(axis=0),.18)
    standardized=o/profile_scale
    profiles=[]
    for (domain,label), items in itertools.groupby(sorted(range(len(idx)),key=lambda i:(rows[idx[i]]['dataset'],labels[idx[i]])),
        key=lambda i:(rows[idx[i]]['dataset'],labels[idx[i]])):
        arr=standardized[list(items)]
        if label:
            profiles.append(dict(source=domain,label=int(label),center=arr.mean(axis=0).tolist(),
                                 spread=np.maximum(arr.std(axis=0),.5).tolist()))
    return dict(net=net,mean=mean,scale=scale,anchor=anchor,profile_scale=profile_scale,profiles=profiles)


def raw_scores(model, rows):
    sequence,pool,ref=stack(rows,model['anchor'])
    logits=np.full((len(rows),N_LABELS),-1e6)
    dist=np.full_like(logits,np.inf)
    if len(ref):
        with torch.inference_mode():
            logits[ref]=model['net'](torch.from_numpy(((sequence-model['mean'])/model['scale']).astype(np.float32))).numpy()
        x=pool/model['profile_scale']
        for profile in model['profiles']:
            delta=(x-profile['center'])/profile['spread']
            d=np.sqrt(np.mean(delta*delta,axis=1))
            label=profile['label']
            dist[ref,label]=np.minimum(dist[ref,label],d)
    return logits,dist


def predict(logits, distances, params):
    p=softmax(logits/params['temperature'],axis=1)
    order=np.argsort(-p,axis=1,kind='stable')
    index=np.arange(len(p));top=order[:,0];runner=order[:,1]
    keep=(top!=0)&(logits.max(axis=1)>-1e5)&(p[index,top]>=params['score'])&((p[index,top]-p[index,runner])>=params['margin'])
    if params['distance'] is not None:
        keep &= distances[index,top]<=params['distance']
    if params['energy'] is not None:
        keep &= logsumexp(logits[:,1:]/params['temperature'],axis=1)*params['temperature']>=params['energy']
    return np.where(keep,top,-1)


def metrics(rows, predicted):
    from sklearn.metrics import confusion_matrix, f1_score
    y=np.array([LABELS.index(row['label']) for row in rows])
    guess=np.asarray(predicted)
    known=y>0
    supported=int(known.sum());unsupported=len(y)-supported
    counts={}
    for i,label in enumerate(LABELS[1:],1):
        counts[label]={'correct':int(((y==i)&(guess==i)).sum()),'total':int((y==i).sum())}
    axes=[0,1,2,3,4,-1]
    return dict(known_total=supported,known_correct=int((known&(y==guess)).sum()),
        known_abstained=int((known&(guess==-1)).sum()),unsupported_total=unsupported,
        unsupported_false_accepts=int((~known&(guess>0)).sum()),
        macro_f1=float(f1_score(y,guess,labels=[i for i in range(1,N_LABELS) if (y==i).any()],
            average='macro',zero_division=0)) if supported else None,
        per_class=counts,axes=[*LABELS,'ABSTAIN'],confusion=confusion_matrix(y,guess,labels=axes).tolist())


def calibrate(model,rows,mode,score_function=raw_scores):
    logits,dist=score_function(model,rows)
    y=np.array([LABELS.index(row['label']) for row in rows]); valid=logits.max(axis=1)>-1e5
    losses=[]
    for t in (.55,.75,1.,1.3,1.65,2.):
        logp=logits[valid]/t-logsumexp(logits[valid]/t,axis=1,keepdims=True)
        losses.append((-logp[np.arange(valid.sum()),y[valid]].mean(),t))
    temperature=min(losses)[1]
    p=softmax(logits/temperature,axis=1)
    order=np.argsort(-p,axis=1,kind='stable');index=np.arange(len(rows));top=order[:,0];nxt=order[:,1]
    score_values=p[index,top];margin_values=score_values-p[index,nxt]
    distances=dist[index,top]
    energy=logsumexp(logits[:,1:]/temperature,axis=1)*temperature
    domains={d:np.array([row['dataset']==d for row in rows]) for d in sorted(set(r['dataset'] for r in rows))}
    counts={d:(mask&(y>0),mask&(y==0)) for d,mask in domains.items()}
    energy_options=[None] if mode!='distance-energy' else [float(np.quantile(energy[valid&(y>0)],q)) for q in (.15,.35,.55,.75)]
    distance_options=[None] if mode=='confidence' else [.75,1.,1.25,1.55,1.85,2.3,3.]
    candidates=[]
    for score,margin,radius,floor in itertools.product((.25,.4,.55,.65,.75,.85,.93,.99,1.),(.05,.15,.28,.4),distance_options,energy_options):
        ok=valid&(top!=0)&(score_values>=score)&(margin_values>=margin)
        if radius is not None: ok&=distances<=radius
        if floor is not None: ok&=energy>=floor
        correct=[(ok&k&(top==y)).sum()/max(1,k.sum()) for k,_ in counts.values()]
        far=[(ok&u).sum()/max(1,u.sum()) for _,u in counts.values()]
        rank=(max(far)<=.05,min(correct),np.mean(correct),-max(far),-np.mean(far),score,margin)
        candidates.append((rank,dict(temperature=temperature,score=score,margin=margin,distance=radius,energy=floor)))
    rank,params=max(candidates,key=lambda pair:pair[0])
    guess=predict(logits,dist,params)
    return rank,params,{d:metrics([r for r,m in zip(rows,mask) if m],guess[mask]) for d,mask in domains.items()}


def write_model(model,params,name):
    return dict(kind='bilstm-attention',representation='sequence',version=26,labels=LABELS,name=name,
        anchor=model['anchor'],mean=model['mean'].tolist(),scale=model['scale'].tolist(),
        support_scale=model['profile_scale'].tolist(),profiles=model['profiles'],policy=params,
        state={n:v.detach().tolist() for n,v in model['net'].state_dict().items()})


def restore(saved):
    net=arch();net.load_state_dict({n:torch.tensor(v) for n,v in saved['state'].items()});net.eval()
    return {**saved,'net':net,**{key:np.asarray(saved[key],dtype=np.float32) for key in ('mean','scale')},
            'profile_scale':np.asarray(saved['support_scale'],dtype=np.float32)}


def run(args):
    torch.set_num_threads(args.threads)
    rows=load_rows(args.manifest,{'amrita':args.amrita_cache,'include':args.include_cache},{'train','validation'})
    specs=[
      ('amrita-only',('amrita',),.35,True,False,False,False),
      ('include-only',('include',),.35,True,False,False,False),
      ('mixed-base',('amrita','include'),.35,False,False,False,False),
      ('mixed-normalized',('amrita','include'),0.,True,True,False,False),
      ('mixed-transfer',('amrita','include'),0.,True,True,True,False),
      ('mixed-hard-negative',('amrita','include'),0.,True,True,True,True),
    ]
    args.output.mkdir(parents=True,exist_ok=True)
    report=[];eligible=[];lodo={}
    for name,sources,anchor,augment,balance,warm,hard in specs:
        fit=[r for r in rows if r['split']=='train' and r['dataset'] in sources]
        val=[r for r in rows if r['split']=='validation' and r['dataset'] in sources]
        model=train(fit,anchor,augment,balance,args.previous if warm else None,hard)
        for mode in ('confidence','distance','distance-energy'):
            rank,params,result=calibrate(model,val,mode)
            tag=f'{name}-{mode}'
            payload=write_model(model,params,tag)
            path=args.output/(tag+'.json')
            path.write_text(json.dumps(payload,separators=(',',':'))+'\n')
            report.append(dict(name=tag,parameters=params,calibration=result,
                training_counts={f'{s}:{l}':c for (s,l),c in Counter((r['dataset'],r['label']) for r in fit).items()}))
            if len(sources)==2:
                eligible.append((rank,tag))
            elif mode=='distance-energy':
                other=[r for r in rows if r['split']=='validation' and r['dataset'] not in sources]
                raw,distance=raw_scores(model,other)
                lodo[tag]={'target':other[0]['dataset'],'metric':metrics(other,predict(raw,distance,params))}
            print(tag,rank,flush=True)
    chosen=max(eligible)[1]
    (args.output/'validation.json').write_text(json.dumps({'selected':chosen,'candidates':report,
        'leave_one_dataset_out':lodo,'selection_manifest_sha256':hashlib.sha256(args.manifest.read_bytes()).hexdigest()},indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('manifest','amrita_cache','include_cache','previous','output'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--threads',type=int,default=2)
    run(parser.parse_args())
