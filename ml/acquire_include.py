"""Acquire a fixed external INCLUDE slice. Ranges fetch individual verified ZIP members."""
import argparse
import csv
import hashlib
import subprocess
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from threading import Lock

BASE = 'https://zenodo.org/api/records/4010759/files'
ARCHIVES = (('Greetings_1of2.zip', 1573733886), ('Greetings_2of2.zip', 1208700458))
GESTURES = {
    '48. Hello': ('HELLO', 5), '55. Thank you': ('THANKS', 5),
    '51. Good Morning': ('BACKGROUND', 4), '53. Good evening': ('BACKGROUND', 4),
    '54. Good night': ('BACKGROUND', 4),
}


def fetch(url, start, length):
    data = subprocess.check_output(['curl', '-fsSL', '--retry', '2', '--max-time', '75', '--max-filesize',
                                    str(length), '--range', f'{start}-{start+length-1}', url])
    if len(data) != length:
        raise OSError(f'Unexpected response size for {url}')
    return data


def acquire(root):
    root.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory() as name:
        for archive, size in ARCHIVES:
            url = f'{BASE}/{archive}/content'
            sparse = Path(name) / archive
            ending = 524288
            with sparse.open('wb') as stream:
                stream.seek(size-ending)
                stream.write(fetch(url, size-ending, ending))
            with zipfile.ZipFile(sparse) as package:
                files = package.infolist()
                selected = []
                for folder, (label, count) in GESTURES.items():
                    matches = sorted((info for info in files if
                                      PurePosixPath(info.filename).parent.name == folder and
                                      PurePosixPath(info.filename).suffix.lower() in ('.mov', '.mp4')),
                                     key=lambda info: info.filename)
                    if matches:
                        for index in range(count):
                            selected.append((label, matches[index*(len(matches)-1)//(count-1)]))
                lock = Lock()

                def save(item):
                    label, info = item
                    local = Path(archive.removesuffix('.zip')) / PurePosixPath(info.filename).parent.name / PurePosixPath(info.filename).name
                    destination = root / local
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    if not destination.exists():
                        next_start = min((entry.header_offset for entry in files if entry.header_offset > info.header_offset),
                                         default=package.start_dir)
                        data = fetch(url, info.header_offset, next_start-info.header_offset)
                        # The ZIP CRC is checked by zipfile for each member before delivery.
                        with lock:
                            with sparse.open('r+b') as output:
                                output.seek(info.header_offset)
                                output.write(data)
                            with zipfile.ZipFile(sparse) as copied:
                                destination.write_bytes(copied.read(info.filename))
                    print(local, flush=True)
                    return (str(local), label, 'include-archive', 'test', 'external-source', archive, info.filename,
                            hashlib.sha256(destination.read_bytes()).hexdigest())
                with ThreadPoolExecutor(max_workers=5) as executor:
                    records.extend(executor.map(save, selected))
    with (root / 'manifest.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(('file', 'label', 'group', 'split', 'scope', 'archive', 'archive_member', 'sha256'))
        writer.writerows(records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    acquire(parser.parse_args().root)
