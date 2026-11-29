"""Reproduce the redistributable V3.0 INCLUDE dictionary from CRC-checked ranges."""
import argparse
import hashlib
import io
import json
import struct
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.request import urlopen

from acquire_include import BASE, fetch
from export_playback_v27 import transcode


def zip_index(archive, size, folders):
    url = f'{BASE}/{archive}/content'
    ending = min(size, 524288)
    correction = size - ending
    with zipfile.ZipFile(io.BytesIO(fetch(url, correction, ending))) as index:
        matches = {}
        for item in sorted(index.infolist(), key=lambda i: i.filename):
            path = PurePosixPath(item.filename)
            folder = str(path.parent)
            if folder in folders and path.suffix.lower() in ('.mov', '.mp4'):
                matches.setdefault(folder, (archive, item, item.header_offset + correction, url))
        return matches


def acquire(job):
    labels, source, cache, output = job
    key, folder, english, hindi, telugu, category = labels
    archive, item, offset, url = source
    raw = cache / (key + PurePosixPath(item.filename).suffix)
    if not raw.exists():
        # Request the maximum ordinary local filename and extra header lengths too.
        header = fetch(url, offset, 30)
        assert header[:4] == b'PK\x03\x04'
        name, extra = struct.unpack_from('<HH', header, 26)
        data = fetch(url, offset + 30 + name + extra, item.compress_size)
        if item.compress_type == zipfile.ZIP_DEFLATED:
            data = zlib.decompress(data, -15)
        elif item.compress_type != zipfile.ZIP_STORED:
            raise ValueError(f'Unexpected compression for {item.filename}')
        if len(data) != item.file_size or zlib.crc32(data) != item.CRC:
            raise ValueError(f'Bad CRC for {item.filename}')
        raw.write_bytes(data)
    data = raw.read_bytes()
    if len(data) != item.file_size or zlib.crc32(data) != item.CRC:
        raise ValueError(f'Cached clip does not match {item.filename}')
    result = output / (key + '.mp4')
    transcode(raw, result)
    print(key, item.filename, flush=True)
    return key, dict(labels=[english, hindi, telugu], category=category, dataset='INCLUDE',
                     license='CC BY 4.0', archive=archive, member=item.filename,
                     sha256=hashlib.sha256(data).hexdigest(),
                     encoded_sha256=hashlib.sha256(result.read_bytes()).hexdigest())


def run(args):
    requests = [line.split('\t') for line in args.selection.read_text().splitlines() if not line.startswith('#')]
    folders = {row[1] for row in requests}
    roots = {name.split('/')[0] for name in folders}
    data = json.loads(args.metadata.read_text()) if args.metadata else json.load(urlopen(BASE.rsplit('/files',1)[0], timeout=45))
    archives = [(r['key'], r['size']) for r in data['files'] if r['key'].rsplit('_', 1)[0] in roots]
    indexed = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for mapping in pool.map(lambda x: zip_index(*x, folders), sorted(archives)):
            for name, entry in mapping.items():
                indexed.setdefault(name, entry)
        missing = folders - indexed.keys()
        if missing:
            raise ValueError(f'Publisher folders not found: {sorted(missing)}')
        args.cache.mkdir(exist_ok=True, parents=True)
        args.output.mkdir(exist_ok=True, parents=True)
        jobs = [(row, indexed[row[1]], args.cache, args.output) for row in requests]
        result = dict(pool.map(acquire, jobs))
    args.catalog.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for field in ('selection', 'cache', 'output', 'catalog'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--metadata', type=Path)
    run(parser.parse_args())
