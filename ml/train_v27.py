"""Variant-aware landmark transfer using only the frozen V2.6 development folds."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from data_v26 import LABELS, load_rows
from reliability_v25 import SequenceModel
from train_v26 import calibrate, stack

NIGHT = LABELS.index('NIGHT')
VARIANT_MAP = (0, 1, 2, 3, 4, 2)
ARMS = {
    'frozen-shared': (False, False, False),
    'frozen-variants': (True, False, False),
    'tuned-variants': (True, True, False),
    'contrastive-variants': (True, True, True),
}


class VariantModel(SequenceModel):
    def __init__(self, variant_count):
        super().__init__('bilstm-attention')
        self.head[1] = nn.Linear(96, variant_count)

    def embedding(self, x):
        sequence = self.encoder(self.embed(x) + self.position)[0]
        weights = self.attention(sequence).softmax(dim=1)
        return torch.cat(((sequence * weights).sum(dim=1), sequence.max(dim=1).values), dim=1)

    def forward(self, x):
        embedding = self.embedding(x)
        return self.head(embedding), embedding


def variant_labels(rows, variants):
    return np.array([5 if variants and row['label'] == 'NIGHT' and row['dataset'] == 'include'
                     else LABELS.index(row['label']) for row in rows])


def contrastive_loss(embedding, target):
    unit = F.normalize(embedding)
    similarities = unit @ unit.T / .15
    diagonal = torch.eye(len(target), dtype=torch.bool)
    positive = target[:, None].eq(target[None, :]) & ~diagonal & target[:, None].ne(0)
    count = positive.sum(dim=1)
    log_probs = similarities - torch.logsumexp(similarities.masked_fill(diagonal, -torch.inf), dim=1)[:, None]
    return -((log_probs * positive).sum(dim=1) / count.clamp_min(1)).sum() / count.gt(0).sum().clamp_min(1)


def normal(sequence, model):
    return torch.from_numpy(((sequence - model['mean']) / model['scale']).astype(np.float32))


def fit(rows, inherited, name):
    variants, tune, contrast = ARMS[name]
    mapping = VARIANT_MAP if variants else VARIANT_MAP[:5]
    net = VariantModel(len(mapping))
    state = {key: torch.tensor(value) for key, value in inherited['state'].items()}
    for key in ('head.1.weight', 'head.1.bias'):
        state[key] = state[key][list(mapping)]
    net.load_state_dict(state)
    net.requires_grad_(tune)
    net.head.requires_grad_(True)
    model = dict(net=net, mean=np.asarray(inherited['mean']), scale=np.asarray(inherited['scale']),
                 anchor=inherited['anchor'], variants=list(mapping))
    x, _, refs = stack(rows, model['anchor'], augment=True)
    y = variant_labels(rows, variants)
    inputs, labels = normal(x, model), torch.from_numpy(y[refs])
    strata = [(rows[i]['dataset'], int(y[i])) for i in refs]
    counts = Counter(strata)
    weights = torch.tensor([1 / counts[key] for key in strata], dtype=torch.float32)
    weights /= weights.mean()
    optimizer = torch.optim.AdamW([
        {'params': net.head.parameters(), 'lr': .002},
        {'params': [p for k, p in net.named_parameters() if p.requires_grad and not k.startswith('head.')], 'lr': .00045},
    ], weight_decay=.025)
    rand = torch.Generator().manual_seed(270)
    net.train()
    for _ in range(20):
        for batch in torch.randperm(len(labels), generator=rand).split(64):
            optimizer.zero_grad(set_to_none=True)
            scores, embeddings = net(inputs[batch])
            loss = (F.cross_entropy(scores, labels[batch], reduction='none', label_smoothing=.025) * weights[batch]).mean()
            if contrast:
                loss = loss + .18 * contrastive_loss(embeddings, labels[batch])
            loss.backward()
            optimizer.step()
    net.eval()
    x, _, refs = stack(rows, model['anchor'])
    with torch.inference_mode():
        _, embedding = net(normal(x, model))
        embeddings = F.normalize(embedding).numpy()
    profiles = []
    for domain, child in sorted({(rows[i]['dataset'], int(y[i])) for i in refs if y[i]}):
        mask = [rows[i]['dataset'] == domain and y[i] == child for i in refs]
        center = embeddings[mask].mean(axis=0)
        center /= max(float(np.linalg.norm(center)), 1e-8)
        profiles.append(dict(dataset=domain, child=child, center=center.tolist(), count=int(sum(mask))))
    return {**model, 'profiles': profiles}


def scores(model, rows):
    x, _, refs = stack(rows, model['anchor'])
    logits = np.full((len(rows), len(LABELS)), -1e6)
    distance = np.full_like(logits, np.inf)
    if not len(refs):
        return logits, distance
    with torch.inference_mode():
        raw, embedding = model['net'](normal(x, model))
        unit = F.normalize(embedding).numpy()
    raw = raw.numpy()
    for parent in range(len(LABELS)):
        children = [i for i, target in enumerate(model['variants']) if target == parent]
        which = raw[:, children].argmax(axis=1)
        logits[refs, parent] = raw[:, children].max(axis=1)
        for child_slot, child in enumerate(children):
            relevant = which == child_slot
            if not relevant.any():
                continue
            for profile in model['profiles']:
                if profile['child'] == child:
                    # Scale cosine distance to reuse the inherited validation grid.
                    delta = 4 * np.maximum(0, 1 - (unit[relevant] @ np.array(profile['center'])))
                    slots = refs[relevant]
                    distance[slots, parent] = np.minimum(distance[slots, parent], delta)
    return logits, distance


def save(model, policy, name, path):
    state = {key: value.detach().tolist() for key, value in model['net'].state_dict().items()}
    payload = {**model, 'state': state, 'mean': model['mean'].tolist(), 'scale': model['scale'].tolist(),
               'policy': policy, 'name': name, 'version': 27, 'labels': LABELS}
    del payload['net']
    path.write_text(json.dumps(payload, separators=(',', ':')) + '\n')


def restore(path):
    payload = json.loads(path.read_text())
    net = VariantModel(len(payload['variants']))
    net.load_state_dict({key: torch.tensor(value) for key, value in payload.pop('state').items()})
    return {**payload, 'net': net.eval(), 'mean': np.array(payload['mean']), 'scale': np.array(payload['scale'])}


def run(args):
    torch.set_num_threads(args.threads)
    rows = load_rows(args.development, {'amrita': args.amrita, 'include': args.include}, {'train', 'validation'})
    fit_rows = [r for r in rows if r['split'] == 'train']
    validation = [r for r in rows if r['split'] == 'validation']
    inherited = json.loads(args.initial.read_text())
    args.output.mkdir(parents=True, exist_ok=True)
    report = {}
    choices = []
    for name in ARMS:
        torch.manual_seed(270)
        model = fit(fit_rows, inherited, name)
        report[name] = {}
        for mode in ('confidence', 'distance', 'distance-energy'):
            rank, policy, result = calibrate(model, validation, mode, scores)
            report[name][mode] = {'policy': policy, 'domains': result}
            identifier = f'{name}-{mode}'
            choices.append((rank, identifier))
            save(model, policy, name, args.output / (identifier + '.json'))
            print(identifier, rank, flush=True)
    result = {'selected': max(choices)[1], 'experiments': report}
    (args.output / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('development', 'amrita', 'include', 'initial', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--threads', type=int, default=3)
    run(parser.parse_args())
