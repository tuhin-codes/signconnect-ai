"""Audit V2.4 observed domains without accessing the V2.5 final test."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np


def inspect(manifest, cache):
    data = []
    hashes = defaultdict(list)
    with manifest.open(newline='') as stream:
        records = list(csv.DictReader(stream))
    for row in records:
        source = manifest.parent / row['file']
        with source.open('rb') as file:
            digest = hashlib.file_digest(file,'sha256').hexdigest()
        hashes[digest].append((row['split'],row['file']))
        with np.load(cache / (row['file']+'.npz'), allow_pickle=False) as archive:
            frames, times = archive['frames'], archive['times']
        crop = cv2.VideoCapture(str(source),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
        width,height,rate = (crop.get(key) for key in (cv2.CAP_PROP_FRAME_WIDTH,cv2.CAP_PROP_FRAME_HEIGHT,cv2.CAP_PROP_FPS))
        crop.release()
        hand = frames[:, :128].reshape(-1,2,64)
        visible = hand[:,:,0] > 0
        scale = np.linalg.norm(hand[:,:,28:30]-hand[:,:,1:3],axis=-1)[visible]
        row_data = dict(split=row['split'],label=row['label'],group=row['group'],width=width,height=height,fps=rate,
                        duration=float(times[-1]/1000) if len(times) else 0,
                        hand_coverage=float(visible.any(axis=1).mean()) if len(frames) else 0,
                        two_hand_coverage=float(visible.all(axis=1).mean()) if len(frames) else 0,
                        palm_scale=float(np.median(scale)) if len(scale) else 0.)
        data.append(row_data)
    return data,hashes


def summary(rows):
    return {key:round(float(np.median([row[key] for row in rows])),4)
            for key in ('width','height','fps','duration','hand_coverage','two_hand_coverage','palm_scale')}


def run(args):
    amrita, original = inspect(args.amrita,args.amrita_cache)
    include, independent = inspect(args.include,args.include_cache)
    payload = {
        'amrita_rows':len(amrita),
        'amrita_groups':{split:sorted({x['group'] for x in amrita if x['split']==split})
                         for split in ('train','validation','test')},
        'cross_source_exact_video_matches':len(set(original)&set(independent)),
        'amrita_cross_split_exact_matches':sum(len(set(split for split,_ in matches))>1 for matches in original.values()),
        'domain_medians':{
            'amrita_known':summary([row for row in amrita if row['label']!='BACKGROUND']),
            'include_regression_known':summary([row for row in include if row['label']!='BACKGROUND']),
            'amrita_unsupported':summary([row for row in amrita if row['label']=='BACKGROUND']),
            'include_regression_unsupported':summary([row for row in include if row['label']=='BACKGROUND']),
        },
    }
    args.report.write_text(json.dumps(payload,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('amrita','amrita_cache','include','include_cache','report'):
        parser.add_argument(name,type=Path)
    run(parser.parse_args())
