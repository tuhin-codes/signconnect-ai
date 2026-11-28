"""Transcode selected Amrita examples without audio for browser playback."""
import argparse
import csv
import subprocess
from pathlib import Path

EXAMPLES = {
    'HELLO': 'Hello -1.mp4',
    'NIGHT': 'Night -1.mp4',
    'SORRY': 'KrishnarajSorry1.mp4',
    'STOP': 'Stop -1.mp4',
    'STUDY': 'Study -1.mp4',
    'THANKS': 'Thankyou -1.mp4',
    'TODAY': 'Today -1.mp4',
    'WELCOME': 'Welcome -1.mp4',
}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with args.manifest.open(newline='') as file:
        rows = {row['label']: row for row in csv.DictReader(file)
                if Path(row['file']).name == EXAMPLES.get(row['label'])}
    for label in EXAMPLES:
        source = args.manifest.parent / rows[label]['file']
        subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(source),
            '-map', '0:v:0', '-map_metadata', '-1', '-an', '-vf', 'scale=-2:384',
            '-c:v', 'libx264', '-crf', '26', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
            str(args.output / f'{label}.mp4'),
        ], check=True)
