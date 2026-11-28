"""Detect likely near-duplicate video pairs by fixed three-frame DCT hashes."""
import argparse
import csv
import itertools
import json
from pathlib import Path

import cv2
import numpy as np


def fingerprint(path):
    cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    signatures=[]
    try:
        for fraction in (.2,.5,.8):
            cap.set(cv2.CAP_PROP_POS_FRAMES,round(max(0,frames-1)*fraction))
            ok,frame=cap.read()
            if not ok:
                return None
            gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            block=cv2.dct(cv2.resize(gray,(32,32),interpolation=cv2.INTER_AREA).astype(np.float32))[:8,:8].ravel()
            signatures.append(block[1:] > np.median(block[1:]))
    finally:
        cap.release()
    return np.concatenate(signatures)


def run(args):
    cv2.setNumThreads(1)
    items=[]
    for tag,manifest in [('amrita',args.amrita),('old_include',args.old_include),('fresh_include',args.fresh_include)]:
        with manifest.open(newline='') as stream:
            for row in csv.DictReader(stream):
                signature=fingerprint(manifest.parent/row['file'])
                items.append((tag,row,signature))
    comparisons, matches=0,[]
    for (source,left,first),(target,right,second) in itertools.combinations(items,2):
        if first is None or second is None:
            continue
        same_split=source==target and left['split']==right['split']
        if same_split:
            continue
        comparisons+=1
        distance=int(np.count_nonzero(first!=second))
        if distance<=8:
            matches.append(dict(distance=distance,left=f"{source}/{left['file']}",right=f"{target}/{right['file']}"))
    args.output.write_text(json.dumps({
        'threshold':8,'bits':189,'sampled':len(items),
        'failed_decodes':sum(item[2] is None for item in items),
        'compared_pairs':comparisons,'candidates':matches,
    },indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('amrita','old_include','fresh_include','output'):
        p.add_argument(name,type=Path)
    run(p.parse_args())
