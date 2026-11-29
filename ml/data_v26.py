"""Build a hash-audited four-gloss development panel and retain all old tests."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

LABELS = ('BACKGROUND','HELLO','NIGHT','THANKS','TODAY')
KEYS = ('dataset','file','group','split','label','original_label','sha256','hands','duration_ms','quality')
CACHE_KIND = 'MediaPipe Tasks Hand Landmarker Float16 v1, same options as V2.5'


def map_label(raw):
    return raw if raw in LABELS else 'BACKGROUND'


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def quality(times, frames):
    visible = (frames[:,0]>0)|(frames[:,64]>0)
    duration = float(times[-1]-times[0]) if len(times)>1 else 0.
    usable = len(times)>=5 and np.isfinite(frames).all() and visible.sum()>=5 and duration>=250
    return int(visible.sum()), duration, 'usable' if usable else 'insufficient'


def make(args):
    output=[]; lookup={}; skipped=[]; audit={}
    reg=[]
    for path in args.regressions:
        with path.open(newline='') as f:
            reg.extend(csv.DictReader(f))
    reserved={row['sha256'] for row in reg if row.get('sha256')}
    for corpus, manifest, cache in [('amrita',args.amrita,args.amrita_cache), ('include',args.include,args.include_cache)]:
        with manifest.open(newline='') as f:
            rows=list(csv.DictReader(f))
        for source in rows:
            p=Path(source['file'])
            fingerprint=source.get('sha256') or digest(manifest.parent/p)
            partition=source['split']
            if corpus=='include' and fingerprint in reserved:
                raise ValueError('INCLUDE development media overlaps a frozen regression')
            cut=(corpus,partition,source['label'])
            if fingerprint in lookup:
                if lookup[fingerprint]!=cut:
                    raise ValueError(f'Media shared by different source, label, or fold: {p}')
                skipped.append(str(p))
                continue
            lookup[fingerprint]=cut
            with np.load(cache/p.parent/(p.name+'.npz'),allow_pickle=False) as data:
                count, duration, status=quality(data['times'],data['frames'])
            output.append(dict(dataset=corpus,file=str(p),group=source['group'],split=partition,
                label=map_label(source['label']),original_label=source['label'],sha256=fingerprint,
                hands=count,duration_ms=f'{duration:.2f}',quality=status))
    for corpus in ('amrita','include'):
        groups=defaultdict(set)
        for row in output:
            if row['dataset']==corpus:
                groups[row['split']].add(row['group'])
        for (first,one),(second,two) in ((x,y) for i,x in enumerate(groups.items()) for y in list(groups.items())[i+1:]):
            if one&two:
                raise ValueError(f'{corpus} group overlap for {first}/{second}')
    for row in output:
        key=f"{row['dataset']}/{row['split']}"
        entry=audit.setdefault(key, {'labels':Counter(),'quality':Counter(),'groups':set()})
        entry['labels'][row['label']]+=1
        entry['quality'][row['quality']]+=1
        entry['groups'].add(row['group'])
    for values in audit.values():
        values['groups']=sorted(values['groups'])
    with args.output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=KEYS,lineterminator='\n')
        w.writeheader();w.writerows(output)
    args.audit.write_text(json.dumps({'folds':audit,'duplicate_paths_excluded':skipped,
                                      'extractor':CACHE_KIND},indent=2)+'\n')


def load_rows(manifest, caches, folds=None):
    with manifest.open(newline='') as f:
        rows=list(csv.DictReader(f))
    selected=[]
    for row in rows:
        if folds and row['split'] not in folds: continue
        p=Path(row['file'])
        with np.load(caches[row['dataset']]/p.parent/(p.name+'.npz'),allow_pickle=False) as data:
            row['times'],row['frames']=data['times'],data['frames']
        selected.append(row)
    return selected


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('amrita','amrita_cache','include','include_cache','output','audit'):
        p.add_argument(name,type=Path)
    p.add_argument('--regressions',type=Path,nargs='*',default=[])
    make(p.parse_args())
