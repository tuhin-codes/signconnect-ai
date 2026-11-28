"""OpenHands 263-class INCLUDE BiLSTM inference using normalized MediaPipe landmarks.

Architecture and preprocessing follow AI4Bharat/OpenHands (Apache-2.0).
See THIRD-PARTY.md for upstream paths, release and scope.
"""
import json
from pathlib import Path
import subprocess
import time

import numpy as np
import torch
from torch import nn

POSE_POINTS = (0, 2, 5, 11, 12, 13, 14)
LEFT_POINTS = (0, 4, 5, 8, 9, 12, 13, 16, 17, 20)
RIGHT_POINTS = LEFT_POINTS
WIDTH, HEIGHT, FPS = 320, 240, 20
MAX_DURATION = 8
MAX_BYTES = 15 * 1024 * 1024


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(256, 256, bias=False)
        self.fc2 = nn.Linear(512, 256, bias=False)

    def forward(self, sequence):
        last = sequence[:, -1]
        weights = (self.fc1(sequence) @ last.unsqueeze(-1)).softmax(dim=1)
        pooled = (sequence * weights).sum(dim=1)
        return self.fc2(torch.cat((pooled, last), dim=1)).tanh()


class OpenHands(nn.Module):
    def __init__(self, classes):
        super().__init__()
        self.rnn = nn.LSTM(54, 128, num_layers=4, bidirectional=True, batch_first=True)
        self.attn_block = Attention()
        self.fc = nn.Linear(256, classes)

    def forward(self, data):
        sequence, _ = self.rnn(data)
        return self.fc(self.attn_block(sequence))


def decode(data):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError('Choose a video no larger than 15 MB.')
    # Decode from memory, restrict FFmpeg input to pipes and supported local video containers,
    # and cap decoded pixels, frames, threads and subprocess lifetime.
    container = 'webm' if data.startswith(b'\x1a\x45\xdf\xa3') else 'mov' if data[4:8] in (b'ftyp', b'moov', b'wide', b'mdat') else None
    if container is None:
        raise ValueError('Choose an MP4, MOV or WebM video.')
    command = [
        'ffmpeg', '-nostdin', '-v', 'error', '-threads', '1', '-max_pixels', '8294400',
        '-protocol_whitelist', 'pipe', '-f', container, '-i', 'pipe:0', '-map', '0:v:0',
        '-an', '-sn', '-dn', '-filter_threads', '1', '-vf',
        f'fps={FPS},scale={WIDTH}:{HEIGHT}', '-frames:v', str(FPS * MAX_DURATION + 1),
        '-threads', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1',
    ]
    try:
        result = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                check=True, timeout=12)
    except (subprocess.SubprocessError, OSError) as error:
        raise ValueError('The server could not decode this video. Try a short MP4 or WebM.') from error
    frames = np.frombuffer(result.stdout, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH, 3)
    if not FPS // 2 <= len(frames) <= FPS * MAX_DURATION:
        raise ValueError('Choose a video between 0.5 and 8 seconds.')
    return frames


def points(component, indices):
    if component is None:
        return np.zeros((len(indices), 2), dtype=np.float32)
    return np.array([(component.landmark[i].x, component.landmark[i].y) for i in indices], dtype=np.float32)


def normalize(data):
    shoulders = data[:, 3:5, :]
    center = shoulders.mean(axis=(0, 1))
    span = np.linalg.norm(shoulders[:, 0] - shoulders[:, 1], axis=1).mean()
    if not np.isfinite(data).all() or span < .02:
        return None
    return ((data - center) / span).transpose(0, 2, 1).reshape(len(data), 54)


class Engine:
    def __init__(self, model_dir: Path):
        import mediapipe as mp
        self.labels = json.loads((model_dir / 'include-classes.json').read_text())
        if len(self.labels) != 263 or len(set(self.labels)) != 263:
            raise ValueError('Expected 263 unique OpenHands class IDs')
        self.network = OpenHands(len(self.labels)).eval()
        self.network.load_state_dict(torch.load(model_dir / 'include-state.pt', weights_only=True,
                                                map_location='cpu'), strict=True)
        # Complexity 1 is bundled by the pinned MediaPipe wheel. No model is downloaded at request time.
        self.tracker = mp.solutions.holistic.Holistic(model_complexity=1, smooth_landmarks=True)

    def close(self):
        self.tracker.close()

    def extract(self, frames):
        track = []
        present = 0
        body = 0
        self.tracker.reset()
        for frame in frames:
            result = self.tracker.process(np.ascontiguousarray(frame))
            pose = result.pose_landmarks
            left = result.left_hand_landmarks
            right = result.right_hand_landmarks
            present += left is not None or right is not None
            body += pose is not None
            track.append(np.concatenate((points(pose, POSE_POINTS), points(left, LEFT_POINTS),
                                         points(right, RIGHT_POINTS)), axis=0))
        if present < max(5, len(frames) // 7) or body < len(frames) // 2:
            return None
        raw = np.stack(track)
        # Trim idle leading and trailing frames while reserving context.
        visible = np.flatnonzero(np.any(raw[:, 7:, :] != 0, axis=(1, 2)))
        start, stop = max(0, int(visible[0]) - 3), min(len(raw), int(visible[-1]) + 4)
        return normalize(raw[start:stop])

    def logits(self, frames):
        data = self.extract(frames)
        if data is None:
            return None
        with torch.inference_mode():
            return self.network(torch.from_numpy(data).unsqueeze(0))[0].numpy()

    def predict(self, data, score=.85, margin=.25):
        start = time.perf_counter()
        logits = self.logits(decode(data))
        result = None
        candidates = []
        if logits is not None:
            probabilities = torch.from_numpy(logits).softmax(0)
            best, order = probabilities.topk(3)
            candidates = [
                {'id': int(index), 'className': self.labels[int(index)], 'score': float(value)}
                for value, index in zip(best, order) if value >= .08
            ]
            if best[0] >= score and best[0] - best[1] >= margin:
                result = candidates[0]
        return {'prediction': result, 'candidates': candidates, 'latencyMs': round((time.perf_counter() - start) * 1000, 1)}
