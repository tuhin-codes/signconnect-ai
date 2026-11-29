"""Extract frozen torchvision MC3-18 features for a lightweight transfer probe."""
import argparse
import csv
import hashlib
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from torchvision.models.video import mc3_18

WEIGHT_SHA256 = 'a90a0ba35ca1242d15b77511ff28bfb29cc596988b5ea36081042f8e2f54212b'
MEAN = torch.tensor([.43216, .394666, .37645]).view(1,3,1,1,1)
STD = torch.tensor([.22803, .22145, .216989]).view(1,3,1,1,1)


def clip(path):
    capture = cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    indices = set(np.linspace(0,max(0,total-1),8).round().astype(int))
    result=[]
    try:
        for index in range(max(1,total)):
            if not capture.grab():
                break
            if index not in indices:
                continue
            ok, frame=capture.retrieve()
            if not ok:
                break
            height,width=frame.shape[:2]
            ratio=80/max(height,width)
            resized=cv2.resize(frame,(round(width*ratio),round(height*ratio)),interpolation=cv2.INTER_AREA)
            canvas=np.full((80,80,3),[110,101,96],dtype=np.uint8)
            y,x=(80-resized.shape[0])//2,(80-resized.shape[1])//2
            canvas[y:y+resized.shape[0],x:x+resized.shape[1]]=cv2.cvtColor(resized,cv2.COLOR_BGR2RGB)
            result.append(canvas)
    finally:
        capture.release()
    if not result:
        raise ValueError(f'No frames can be sampled from {path}')
    while len(result)<8:
        result.append(result[-1])
    return torch.from_numpy(np.stack(result)).permute(3,0,1,2)


def run(args):
    with args.manifest.open(newline='') as stream:
        files=[Path(row['file']) for row in csv.DictReader(stream) if row['split'] in args.splits]
    torch.set_num_threads(args.threads)
    cv2.setNumThreads(1)
    model=mc3_18(weights=None)
    with args.weights.open('rb') as checkpoint:
        sha=hashlib.file_digest(checkpoint,'sha256').hexdigest()
    if sha != WEIGHT_SHA256:
        raise ValueError('Unexpected upstream MC3-18 weight digest')
    model.load_state_dict(torch.load(args.weights,map_location='cpu',weights_only=True))
    model.fc=torch.nn.Identity()
    model=model.eval()
    started=time.perf_counter()
    pending=[]
    with torch.inference_mode():
        for file in files:
            output=args.cache / file.parent / (file.name+'.npy')
            if output.exists():
                continue
            pending.append((file,output))
        for start in range(0,len(pending),args.batch):
            group=pending[start:start+args.batch]
            inputs=torch.stack([clip(args.manifest.parent/file) for file,_ in group]).float()/255
            features=model((inputs-MEAN)/STD).numpy()
            for (_,output),feature in zip(group,features):
                output.parent.mkdir(parents=True,exist_ok=True)
                np.save(output,feature,allow_pickle=False)
            print(start+len(group),len(pending),round(time.perf_counter()-started,2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('manifest',type=Path)
    parser.add_argument('weights',type=Path)
    parser.add_argument('cache',type=Path)
    parser.add_argument('--splits',nargs='+',default=['train','validation'])
    parser.add_argument('--threads',type=int,default=4)
    parser.add_argument('--batch',type=int,default=4)
    run(parser.parse_args())
