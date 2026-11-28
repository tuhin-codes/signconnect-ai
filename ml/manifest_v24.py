"""Freeze the inherited Amrita groups and add disjoint unknown glosses."""
import argparse
import csv
import hashlib
import re
import zipfile
from pathlib import Path, PurePosixPath

TRAIN_UNKNOWN = {1, 2, 3, 4, 5, 6, 11, 12, 13, 14, 15, 16, 17, 18}
VAL_UNKNOWN = {19, 20, 21, 22, 23, 24, 25, 26}
TEST_UNKNOWN = {28, 29, 35, 37, 40, 43, 46, 48}
GROUPS = {
    'train': {'camera-0403', 'nachiketh', 'space-dash', 'uppercase'},
    'validation': {'manideep'},
    'test': {'krishnaraj', 'mov'},
}


def group(original):
    name = original.stem
    if match := re.match(r'(krishnaraj|manideep|nachiketh)', name, re.I):
        return match[1].lower()
    if re.fullmatch(r'0403\(\d+\)', name):
        return 'camera-0403'
    if re.fullmatch(r'[A-Za-z ]+ -[1-3]', name):
        return 'space-dash'
    if re.fullmatch(r'[A-Za-z ]+[1-3]', name) and original.suffix.lower() == '.mov':
        return 'mov'
    if re.fullmatch(r'[A-Z ]+ [1-3]', name):
        return 'uppercase'
    return None


def write_manifest(archive, prior, root):
    with prior.open(newline='') as stream:
        inherited = {row['file']: row for row in csv.DictReader(stream)}
    rows = []
    fingerprints = {}
    with zipfile.ZipFile(archive) as source:
        for info in sorted(source.infolist(), key=lambda item: item.filename):
            name = PurePosixPath(info.filename)
            if len(name.parts) != 3 or name.suffix.lower() not in {'.mov', '.mp4'}:
                continue
            relative = str(PurePosixPath(*name.parts[1:]))
            row = inherited.get(relative)
            if row:
                split = row['split']
                # The old six unknown words appeared in all splits. Keep their
                # test clips as a historical regression only.
                if row['label'] == 'BACKGROUND' and split != 'test':
                    continue
                cohort = row['signer']
                label = row['label']
                scope = 'legacy'
            else:
                index = name.parent.name.split('.')[0]
                if not index.isdecimal():
                    continue
                number = int(index)
                partition = next((s for s, classes in [
                    ('train', TRAIN_UNKNOWN), ('validation', VAL_UNKNOWN), ('test', TEST_UNKNOWN),
                ] if number in classes), None)
                cohort = group(name)
                if not partition or cohort not in GROUPS[partition]:
                    continue
                split, label, scope = partition, 'BACKGROUND', 'novel-gloss'
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_file():
                target.write_bytes(source.read(info))
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            previous = fingerprints.get(digest)
            if previous:
                if previous != (split, label):
                    raise ValueError(f'Media appears with conflicting class or split: {relative}')
                continue
            fingerprints[digest] = (split, label)
            rows.append(dict(file=relative, label=label, group=cohort, split=split, scope=scope))
    with (root / 'manifest.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=('file', 'label', 'group', 'split', 'scope'), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('prior', type=Path)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    write_manifest(args.archive, args.prior, args.root)
