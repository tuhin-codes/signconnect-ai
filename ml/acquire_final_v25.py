"""Freeze a new, dataset-independent INCLUDE sample before scoring V2.5."""
import argparse
import csv
import hashlib
import io
import struct
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from acquire_include import ARCHIVES, BASE, fetch

SPEC = {
    'Greetings_1of2.zip': {'48. Hello': ('HELLO', 5), '49. How are you': ('BACKGROUND', 4),
                           '51. Good Morning': ('BACKGROUND', 4)},
    'Greetings_2of2.zip': {'55. Thank you': ('THANKS', 5), '53. Good evening': ('BACKGROUND', 4),
                           '54. Good night': ('BACKGROUND', 4)},
    'Days_and_Time_1of3.zip': {'73. Today': ('TODAY', 5), '66. Sunday': ('BACKGROUND', 4)},
    'Days_and_Time_2of3.zip': {'74. Tomorrow': ('BACKGROUND', 4)},
    'Days_and_Time_3of3.zip': {'85. Night': ('NIGHT', 5), '82. Morning': ('BACKGROUND', 4)},
}
SIZES = dict([*ARCHIVES, ('Days_and_Time_1of3.zip', 1244115203),
              ('Days_and_Time_2of3.zip', 1016797379), ('Days_and_Time_3of3.zip', 852955661)])
COLUMNS = ('file', 'label', 'group', 'split', 'scope', 'archive', 'archive_member', 'sha256')


def write(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def acquire(root, regression, prefix):
    root.mkdir(parents=True, exist_ok=True)
    with regression.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    excluded = {(row['archive'], row['archive_member']) for row in rows}
    old_hashes = {row['sha256'] for row in rows}
    jobs = []
    for archive, catalog in SPEC.items():
        url = f'{BASE}/{archive}/content'
        tail = zipfile.ZipFile(io.BytesIO(fetch(url, SIZES[archive]-524288, 524288)))
        files = tail.infolist()
        # ZIP offsets are adjusted when only its tail is loaded.
        correction = SIZES[archive]-524288
        for folder, (label, count) in catalog.items():
            members = [file for file in files if file.filename.split('/')[-2] == folder
                       and file.filename.lower().endswith(('.mov', '.mp4'))
                       and (archive, file.filename) not in excluded]
            members.sort(key=lambda item: hashlib.sha256(f'v25-final:{archive}/{item.filename}'.encode()).digest())
            if len(members) < count:
                raise ValueError(f'Too few new members for {folder}')
            for item in members[:count]:
                local = str(Path(archive.removesuffix('.zip')) / folder / Path(item.filename).name)
                pos = item.header_offset + correction
                next_pos = min((file.header_offset+correction for file in files
                                if file.header_offset > item.header_offset), default=tail.start_dir+correction)
                record = (local, label, 'include-identity-unverified', 'test', 'v25-frozen-final', archive, item.filename)
                jobs.append((record, url, item, pos, next_pos-pos))
    write(root/'frozen-selection.csv', [(*record, '') for record, *_ in jobs])
    print('FROZEN', len(jobs), flush=True)
    lock = Lock()

    def save(entry):
        record, url, item, pos, size = entry
        target = root / record[0]
        if not target.exists():
            local_archive = prefix / record[5] if prefix else None
            if local_archive and local_archive.is_file() and local_archive.stat().st_size >= pos+size:
                with local_archive.open('rb') as stream:
                    stream.seek(pos)
                    blob = stream.read(size)
            else:
                blob = fetch(url, pos, size)
            signature = blob[:4]
            if signature != b'PK\x03\x04':
                raise ValueError(f'Bad ZIP member header for {record[0]}')
            names, extra = struct.unpack_from('<HH', blob, 26)
            at = 30 + names + extra
            data = blob[at:at+item.compress_size]
            if item.compress_type == zipfile.ZIP_DEFLATED:
                data = zlib.decompress(data, -15)
            elif item.compress_type != zipfile.ZIP_STORED:
                raise ValueError('Unexpected ZIP compression')
            if len(data) != item.file_size or zlib.crc32(data) != item.CRC:
                raise ValueError(f'Bad ZIP CRC for {record[0]}')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        with lock:
            if digest in old_hashes:
                raise ValueError(f'Duplicate in final pool: {record[0]}')
            old_hashes.add(digest)
        print(record[0], flush=True)
        return (*record, digest)

    with ThreadPoolExecutor(max_workers=8) as pool:
        manifest = list(pool.map(save, jobs))
    write(root/'manifest.csv', manifest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--regression', type=Path, required=True)
    parser.add_argument('--prefix', type=Path)
    args = parser.parse_args()
    acquire(args.root, args.regression, args.prefix)
