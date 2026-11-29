"""Export one accessible, silent CC BY example per available verified publisher folder."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def transcode(source, target):
    subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-y', '-threads', '1', '-i', str(source), '-map', '0:v:0',
        '-map_metadata', '-1', '-map_chapters', '-1', '-an', '-vf', 'scale=-2:384,setsar=1',
        '-c:v', 'libx264', '-threads', '1', '-crf', '27', '-pix_fmt', 'yuv420p', '-movflags',
        '+faststart', str(target),
    ], check=True)
    metadata = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                                        '-of', 'json', str(target)])
    data = json.loads(metadata)
    if [s['codec_name'] for s in data['streams']] != ['h264'] or float(data['format']['duration']) < .5:
        raise ValueError(f'Invalid playback asset: {target}')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args):
    catalog = json.loads(args.catalog.read_text())
    assets = {}
    for label, (_, _, _, folder) in catalog.items():
        if folder.startswith('include:'):
            assets[label] = (args.include / folder.removeprefix('include:'), args.include, 'INCLUDE')
            continue
        candidates = [p for p in (args.amrita / folder).iterdir()
                      if p.is_file() and p.suffix.lower() in ('.mp4', '.mov', '.avi')]
        # Prefer the publisher's named, nonnumeric examples where available.
        candidates.sort(key=lambda p: (not p.stem[0].isalpha(), p.suffix.lower() != '.mp4', p.name.casefold()))
        assets[label] = (candidates[0], args.amrita, 'Amrita SLR v1')
    assets['HELLO-INCLUDE'] = (args.include / 'Greetings_1of2/48. Hello/MVI_0030.MOV', args.include, 'INCLUDE')
    results = []
    args.output.mkdir(exist_ok=True, parents=True)
    for label, (source, root, dataset) in assets.items():
        target = args.output / (label + '.mp4')
        transcode(source, target)
        results.append(dict(label=label, dataset=dataset, license='CC BY 4.0', member=str(source.relative_to(root)),
                            source_sha256=digest(source), distribution_sha256=digest(target)))
    args.provenance.write_text(json.dumps(results, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('amrita', 'include', 'catalog', 'output', 'provenance'):
        parser.add_argument(name, type=Path)
    run(parser.parse_args())
