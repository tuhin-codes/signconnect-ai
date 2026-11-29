"""Recreate the frozen ISLVT stress inputs from the publisher's file URLs."""
import argparse
import csv
import hashlib
import shutil
import subprocess
from pathlib import Path


def restore(provenance, manifest, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with provenance.open(newline='') as stream:
        for row in csv.DictReader(stream):
            name = Path(row['filename'])
            if len(name.parts) != 1:
                raise ValueError('Unexpected path in provenance')
            destination = folder / name
            if not destination.exists():
                temporary = destination.with_suffix('.part')
                subprocess.run(['curl', '-fLsS', '--retry', '2', '--max-time', '120', row['url'],
                                '-o', str(temporary)], check=True)
                if hashlib.sha256(temporary.read_bytes()).hexdigest() != row['sha256']:
                    raise ValueError(f'Checksum mismatch: {name}')
                temporary.replace(destination)
            elif hashlib.sha256(destination.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError(f'Checksum mismatch: {name}')
    shutil.copyfile(manifest, folder / 'manifest.csv')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('provenance', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    restore(args.provenance, args.manifest, args.folder)
