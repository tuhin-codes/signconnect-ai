"""Install the pinned official OpenHands INCLUDE release without executing pickle code."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

RELEASE = 'https://github.com/AI4Bharat/OpenHands/releases/download/checkpoints_v1'
WEIGHTS = ('include_lstm.zip', '22e3b923fa066dd37c7ae44899fe00dacc737df61f00c730853b77f7ab58018d')
METADATA = ('include_metadata.zip', 'f4d229aaf56cc85266feb9d8526407513382113294dbe75fc3772f881d0fc6e3')


def archive(spec, archives, max_bytes=25_000_000):
    name, digest = spec
    if archives:
        chunk = (archives / name).read_bytes()
    else:
        with urlopen(f'{RELEASE}/{name}', timeout=90) as result:
            chunk = result.read(max_bytes + 1)
    if hashlib.sha256(chunk).hexdigest() != digest:
        raise ValueError(f'Official checkpoint archive digest mismatch: {name}')
    return ZipFile(io.BytesIO(chunk))


def install(target, archives=None):
    import torch

    target.mkdir(exist_ok=True, parents=True)
    with archive(METADATA, archives) as source:
        table = source.read('Train_Test_Split/train_include.csv').decode()
    labels = sorted({row['Word'] for row in csv.DictReader(io.StringIO(table))})
    if len(labels) != 263:
        raise ValueError('Unexpected upstream class map')
    with archive(WEIGHTS, archives) as source:
        packaged = source.read('include/lstm/epoch=294-step=63719.ckpt')

    # The pinned archive contains unused Lightning callback classes. The inert
    # aliases permit the restricted tensor loader to skip this old metadata.
    aliases = []
    for module, cls in (('model_checkpoint', 'ModelCheckpoint'), ('early_stopping', 'EarlyStopping')):
        stub = type(cls, (), {})
        stub.__module__ = 'pytorch_lightning.callbacks.' + module
        aliases.append(stub)
    with torch.serialization.safe_globals(aliases):
        checkpoint = torch.load(io.BytesIO(packaged), weights_only=True, map_location='cpu')
    state = {key.removeprefix('model.decoder.'): value for key, value in checkpoint['state_dict'].items()}
    from .openhands import OpenHands
    OpenHands(len(labels)).load_state_dict(state, strict=True)
    temp = target / 'include-state.tmp'
    torch.save(state, temp)
    temp.replace(target / 'include-state.pt')
    (target / 'include-classes.json').write_text(json.dumps(labels, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('target', type=Path)
    parser.add_argument('--archives', type=Path, help='Directory containing official ZIP files with unchanged names')
    parser.add_argument('--reuse', action='store_true', help='Reuse this deployment’s existing installed files')
    args = parser.parse_args()
    ready = all((args.target / name).is_file() for name in ('include-state.pt', 'include-classes.json'))
    if not (args.reuse and ready):
        install(args.target, args.archives)
