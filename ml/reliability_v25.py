"""Train and select V2.5 candidates without opening regression or final tests."""
import argparse
import csv
import hashlib
import json
import time

from pathlib import Path

import numpy as np
import torch
from scipy.special import softmax
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from torch import nn

from benchmark_v24 import outcome
from features_v24 import vector

LABELS = np.array(['BACKGROUND', 'HELLO', 'NIGHT', 'SORRY', 'STOP', 'STUDY', 'THANKS', 'TODAY', 'WELCOME'])
JITTER = ((0, 0), (.05, -.05), (.11, 0), (0, -.11), (-.06, 0), (0, .06))
STEPS, CHANNELS = 10, 68
ARCHITECTURES = ('pooled', 'mlp', 'lstm', 'bilstm-attention', 'tcn', 'transformer')


def read(manifest, caches, splits, video=None):
    with manifest.open(newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['split'] in splits]
    for row in rows:
        path = Path(row['file'])
        with np.load(caches / path.parent / (path.name + '.npz'), allow_pickle=False) as data:
            row['times'], row['frames'] = data['times'], data['frames']
        if video:
            row['video'] = np.load(video / path.parent / (path.name+'.npy'), allow_pickle=False)
    return rows


def flip(frames):
    # Swap reported hands and reflect the horizontal coordinate convention.
    result = frames[:, np.r_[64:128, :64]].copy()
    for offset in (0, 64):
        result[:, offset+1:offset+64:3] *= -1
    return result


def descriptor(row, jitter=(0, 0), mirror=False, mode='temporal'):
    frames = flip(row['frames']) if mirror else row['frames']
    return vector(row['times'], frames, mode, 'hand', jitter=jitter, anchor_weight=.35)


def inactive(row):
    # These segments contain actual video frames from a before/after interval
    # where the detector did not report either hand. No synthetic test rows.
    t, x = row['times'], row['frames']
    active = np.flatnonzero((x[:, 0] + x[:, 64]) > 0)
    if len(active):
        if active[0] >= 6:
            yield t[:active[0]], x[:active[0]]
        if len(t)-active[-1]-1 >= 6:
            yield t[active[-1]+1:], x[active[-1]+1:]


def prepare(rows, representation, training, encoder=False, mirrored=False):
    features, labels, ids = [], [], []
    for index, row in enumerate(rows):
        if encoder:
            variants = [row['video']]
        elif training:
            variants = [descriptor(row, jitter) for jitter in JITTER]
            if mirrored:
                variants.extend(descriptor(row, jitter, mirror=True) for jitter in JITTER[:3])
        else:
            variants = [descriptor(row)]
        for feature in variants:
            if feature is None:
                continue
            if representation == 'pooled' and not encoder:
                feature = feature[-204:]
            elif representation == 'sequence' and not encoder:
                feature = feature[:STEPS*CHANNELS].reshape(STEPS, CHANNELS)
            features.append(feature)
            labels.append(int(np.searchsorted(LABELS, row['label'])))
            ids.append(index)
    return np.asarray(features, dtype=np.float32), np.asarray(labels), np.asarray(ids, dtype=int)


class SequenceModel(nn.Module):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.embed = nn.Linear(CHANNELS, 40)
        self.position = nn.Parameter(torch.zeros(1, STEPS, 40))
        features = 40
        if kind == 'lstm':
            self.encoder = nn.LSTM(40, 40, batch_first=True)
        elif kind == 'bilstm-attention':
            self.encoder = nn.LSTM(40, 24, batch_first=True, bidirectional=True)
            features = 48
        elif kind == 'tcn':
            self.encoder = nn.Sequential(nn.Conv1d(40, 40, 3, padding=1), nn.GELU(),
                                         nn.Conv1d(40, 40, 3, dilation=2, padding=2), nn.GELU(),
                                         nn.Conv1d(40, 40, 3, padding=1), nn.GELU())
        else:
            layer = nn.TransformerEncoderLayer(40, 4, dim_feedforward=80, dropout=.12, batch_first=True)
            self.encoder = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.attention = nn.Linear(features, 1)
        self.head = nn.Sequential(nn.Dropout(.18), nn.Linear(features*2, len(LABELS)))

    def forward(self, x):
        x = self.embed(x) + self.position
        if self.kind in ('lstm', 'bilstm-attention'):
            x = self.encoder(x)[0]
        elif self.kind == 'tcn':
            x = self.encoder(x.transpose(1, 2)).transpose(1, 2)
        else:
            x = self.encoder(x)
        attention = self.attention(x).softmax(dim=1)
        return self.head(torch.cat(((x*attention).sum(dim=1), x.max(dim=1).values), dim=1))


def scaler_fit(x):
    mean = x.reshape(-1, x.shape[-1]).mean(axis=0)
    std = x.reshape(-1, x.shape[-1]).std(axis=0)
    return mean, np.maximum(std, .15)


def fit(kind, rows, mirrored=False):
    video = kind == 'video-transfer'
    representation = 'pooled' if kind == 'pooled' else 'temporal' if kind == 'mlp' or video else 'sequence'
    x, y, _ = prepare(rows, representation, True, encoder=video, mirrored=mirrored)
    mean, scale = scaler_fit(x)
    normalized = (x-mean)/scale
    torch.manual_seed(25)
    if kind in ('pooled', 'video-transfer'):
        model = LogisticRegression(C=.05, max_iter=600, class_weight='balanced').fit(normalized, y)
    else:
        model = (nn.Sequential(nn.Linear(x.shape[-1], 48), nn.ReLU(), nn.Dropout(.2), nn.Linear(48, len(LABELS)))
                 if kind == 'mlp' else SequenceModel(kind))
        weights = torch.from_numpy((len(y)/(len(LABELS)*np.bincount(y))).astype(np.float32))
        loss = nn.CrossEntropyLoss(weight=weights, label_smoothing=.04)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.0025, weight_decay=.025)
        inputs, targets = torch.from_numpy(normalized), torch.from_numpy(y)
        rng = torch.Generator().manual_seed(250)
        model.train()
        for _ in range(38):
            for batch in torch.randperm(len(y), generator=rng).split(64):
                optimizer.zero_grad(set_to_none=True)
                loss(model(inputs[batch]), targets[batch]).backward()
                nn.utils.clip_grad_norm_(model.parameters(), 2)
                optimizer.step()
        model.eval()
    # A shared skeleton support model is fit only on real training clips.
    original, labels, _ = prepare(rows, 'pooled', False)
    if mirrored:
        reflected = np.array([descriptor(row, mirror=True)[-204:] for row in rows
                              if descriptor(row, mirror=True) is not None])
        original = np.concatenate((original, reflected))
        labels = np.tile(labels, 2)
    floored = np.maximum(original.std(axis=0), .18)
    scaled = original/floored
    centers = np.stack([scaled[labels == index].mean(axis=0) for index in range(len(LABELS))])
    distribution = np.stack([np.maximum(scaled[labels == index].std(axis=0), .45)
                             for index in range(len(LABELS))])
    return {'kind':kind,'representation': representation,'model':model,'mean':mean,'scale':scale,
            'support_scale':floored,'centers':centers,'spread':distribution}


def evaluate_scores(candidate, rows):
    kind = candidate['kind']
    x, _, indices = prepare(rows, candidate['representation'], False, encoder=kind == 'video-transfer')
    scores = np.full((len(rows), len(LABELS)), -1e6)
    if len(indices):
        inputs = (x-candidate['mean'])/candidate['scale']
        if isinstance(candidate['model'], LogisticRegression):
            scores[indices] = candidate['model'].decision_function(inputs)
        else:
            with torch.inference_mode():
                scores[indices] = candidate['model'](torch.from_numpy(inputs)).numpy()
    distance = np.full_like(scores, np.inf)
    x, _, indices = prepare(rows, 'pooled', False)
    if len(indices):
        delta = x[:, None, :]/candidate['support_scale']-candidate['centers'][None,:,:]
        distance[indices] = np.sqrt(np.mean((delta/candidate['spread'][None,:,:])**2, axis=-1))
    return scores, distance


def prediction(scores, distance, params):
    temperature, score, margin, support = params
    p = softmax(scores / temperature, axis=1)
    best = np.argsort(p, axis=1, kind='stable')[:, -2:]
    i = np.arange(len(p))
    top = best[:, 1]
    accept = ((top != 0) & (p[i, top] >= score) & (p[i, top]-p[i, best[:,0]] >= margin)
              & (distance[i, top] <= support) & (scores[i, top] > -1e5))
    return np.where(accept, LABELS[top], 'ABSTAIN')


def calibrate(scores, distance, rows, support_enabled, target_far=.05):
    expected = np.array([int(np.searchsorted(LABELS, row['label'])) for row in rows])
    valid = scores.max(axis=1) > -1e5
    loss = []
    for temperature in (.65, .85, 1, 1.25, 1.6, 2):
        p = softmax(scores[valid]/temperature, axis=1)
        loss.append((-np.log(np.maximum(p[np.arange(len(p)),expected[valid]], 1e-9)).mean(), temperature))
    temperature = min(loss)[1]
    solutions = []
    limit = (.55, .70, .85, 1., 1.2, 1.45, 1.75, 2.1) if support_enabled else (1e6,)
    true = LABELS[expected]
    known = true != 'BACKGROUND'
    for score in (.25, .35, .45, .55, .65, .75, .85, .92):
        for margin in (.05, .15, .25, .35):
            for support in limit:
                params = temperature, score, margin, support
                inferred = prediction(scores, distance, params)
                false = int((~known & (inferred != 'ABSTAIN')).sum())
                correct = int((known & (inferred == true)).sum())
                # Validation-only policy, favor the target ceiling first.
                rank = (false/(~known).sum() <= target_far, correct, -false, -support, score, margin)
                solutions.append((rank, params))
    rank, params = max(solutions)
    return rank, params, outcome(rows, prediction(scores, distance, params), LABELS)


def serialize(candidate, parameters):
    model = candidate['model']
    base = {'kind':candidate['kind'],'representation':candidate['representation'],'parameters':parameters,
            **{key:candidate[key].tolist() for key in ('mean','scale','support_scale','centers','spread')}}
    if isinstance(model,LogisticRegression):
        base['layers'] = [{'weights':model.coef_.tolist(),'bias':model.intercept_.tolist()}]
    elif candidate['kind'] == 'mlp':
        base['layers'] = [{'weights':layer.weight.detach().tolist(),'bias':layer.bias.detach().tolist()}
                          for layer in (model[0],model[3])]
    else:
        base['state'] = {key:value.detach().tolist() for key,value in model.state_dict().items()}
    return base


def restore(base):
    # JSON weights are numerical data. No Python or JS code deserialization.
    kind = base['kind']
    if kind in ('pooled','video-transfer'):
        model = LogisticRegression()
        model.classes_ = np.arange(len(LABELS))
        model.coef_, model.intercept_ = np.array(base['layers'][0]['weights']), np.array(base['layers'][0]['bias'])
    elif kind == 'mlp':
        model = nn.Sequential(nn.Linear(len(base['mean']),48),nn.ReLU(),nn.Dropout(.2),nn.Linear(48,len(LABELS)))
        with torch.no_grad():
            for layer, saved in zip((model[0],model[3]),base['layers']):
                layer.weight.copy_(torch.tensor(saved['weights']))
                layer.bias.copy_(torch.tensor(saved['bias']))
        model.eval()
    else:
        model = SequenceModel(kind)
        model.load_state_dict({key:torch.tensor(value) for key,value in base['state'].items()})
        model.eval()
    return {**base,'model':model, **{key:np.asarray(base[key],dtype=np.float32)
            for key in ('mean','scale','support_scale','centers','spread')}}


def run(args):
    torch.set_num_threads(args.threads)
    if args.command == 'train':
        rows = read(args.manifest,args.cache,{'train','validation'},args.video)
        train = [row for row in rows if row['split']=='train']
        val = [row for row in rows if row['split']=='validation']
        assert {row['group'] for row in train}.isdisjoint(row['group'] for row in val)
        inactive_samples = sum(sum(1 for _ in inactive(row)) for row in train)
        report, choices = [], []
        args.output.mkdir(parents=True,exist_ok=True)
        for kind in args.only or (*ARCHITECTURES, *(['video-transfer'] if args.video else [])):
            for mirrored in ([False,True] if kind in ('pooled','mlp') else [False]):
                can = fit(kind,train,mirrored)
                logits, distance = evaluate_scores(can,val)
                for support in (False,True):
                    rank, params, metrics = calibrate(logits,distance,val,support)
                    name = f'{kind}{"-mirror" if mirrored else ""}{"-support" if support else ""}'
                    serialized = serialize(can,params)
                    filename = args.output/(name+'.json')
                    filename.write_text(json.dumps(serialized,separators=(',',':'))+'\n')
                    record = {'name':name,'validation':metrics,'parameters':params,'bytes':filename.stat().st_size}
                    report.append(record)
                    choices.append((rank,name, kind in ('pooled','mlp')))
                    print(name,rank,flush=True)
        best = max(choices)[1]
        browser = max((item for item in choices if item[2]), default=(None, None, None))[1]
        (args.output/'selection.json').write_text(json.dumps({
            'training':len(train),'calibration':len(val),'inactive_intervals_verified_no_hand':inactive_samples,
            'chosen_overall':best,'best_linear_or_mlp':browser,'candidates':report,
        },indent=2)+'\n')
    else:
        base = json.loads(args.model.read_text())
        can = restore(base)
        rows = read(args.manifest,args.cache,{'test'},args.video if can['kind']=='video-transfer' else None)
        start = time.perf_counter()
        scores, distance = evaluate_scores(can,rows)
        inferred = prediction(scores,distance,base['parameters'])
        report = outcome(rows,inferred,LABELS)
        report.update({'candidate':args.model.stem,'model_sha256':hashlib.sha256(args.model.read_bytes()).hexdigest(),
                       'model_bytes':args.model.stat().st_size,'batch_mean_ms':(time.perf_counter()-start)*1000/len(rows),
                       'predictions':[{'file':row['file'],'expected':row['label'],'prediction':label}
                                      for row,label in zip(rows,inferred)]})
        args.report.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=('train','evaluate'))
    p.add_argument('manifest',type=Path)
    p.add_argument('cache',type=Path)
    p.add_argument('--video',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--model',type=Path)
    p.add_argument('--report',type=Path)
    p.add_argument('--threads',type=int,default=2)
    p.add_argument('--only',nargs='+',choices=(*ARCHITECTURES,'video-transfer'))
    run(p.parse_args())
