"""Evaluate the official INCLUDE BERT as a research replacement for OpenHands BiLSTM."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn
from transformers import BertConfig
from transformers.models.bert.modeling_bert import BertLayer

from benchmark_openhands_v27 import run
from server.checkpoint import archive
from server.openhands import Engine

WEIGHTS = ('include_bert.zip', '5bbbf68a33e94a11b3b9d0d2d505832890639f132a74fe86249e00c0834571f4')
MEMBER = 'include/bert/epoch=328-step=18094.ckpt'


class PositionEmbedding(nn.Module):
    def __init__(self):
        super().__init__()
        self.position_embeddings = nn.Embedding(121, 96)
        self.LayerNorm = nn.LayerNorm(96, eps=1e-12)
        self.register_buffer('position_ids', torch.arange(121).unsqueeze(0))

    def forward(self, values):
        return self.LayerNorm(values + self.position_embeddings(self.position_ids[:, :values.shape[1]]))


class BertDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        config = BertConfig(hidden_size=96, num_attention_heads=6, num_hidden_layers=6)
        config._attn_implementation = 'eager'
        self.cls_param = nn.Parameter(torch.empty(96))
        self.l1 = nn.Linear(54, 96)
        self.embedding = PositionEmbedding()
        self.layers = nn.ModuleList(BertLayer(config) for _ in range(6))
        self.l2 = nn.Linear(96, 263)

    def forward(self, values):
        sequence = torch.cat((self.cls_param.expand(values.size(0), 1, -1), self.l1(values)), dim=1)
        sequence = self.embedding(sequence)
        for layer in self.layers:
            sequence = layer(sequence)[0]
        # Evaluate without the upstream script's hard-wired inference dropout.
        return self.l2(sequence[:, 0])


class BertEngine(Engine):
    def __init__(self, path, archives):
        super().__init__(path)
        decoder = BertDecoder().eval()
        with archive(WEIGHTS, archives, max_bytes=50_000_000) as source:
            data = source.read(MEMBER)
        aliases = []
        for module, name in (('model_checkpoint', 'ModelCheckpoint'), ('early_stopping', 'EarlyStopping')):
            stub = type(name, (), {})
            stub.__module__ = 'pytorch_lightning.callbacks.' + module
            aliases.append(stub)
        with torch.serialization.safe_globals(aliases):
            payload = torch.load(io.BytesIO(data), weights_only=True, map_location='cpu')
        state = {key.removeprefix('model.decoder.'): value for key, value in payload['state_dict'].items()}
        decoder.load_state_dict(state)
        self.network = decoder

    def extract(self, frames):
        data = super().extract(frames)
        if data is None:
            return None
        # Match the published fixed-frame transformer input with the common adapter.
        return data[np.linspace(0, len(data) - 1, 120).astype(int)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path, help='Verified BiLSTM model directory supplying the class map')
    parser.add_argument('report', type=Path)
    parser.add_argument('--archives', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, nargs='+', required=True)
    parser.add_argument('--media', type=Path, nargs='+', required=True)
    args = parser.parse_args()
    args.fold = None
    args.split_root = False
    args.score, args.margin = .85, .25
    run(args, lambda path: BertEngine(path, args.archives))
