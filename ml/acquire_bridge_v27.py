"""Index public Bridge Parquet via column ranges and extract a locked evaluation slice."""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

import pyarrow.parquet as pq

INDEX = 'https://datasets-server.huggingface.co/parquet?dataset=bridgeconn%2Fsign-dictionary-isl'
COLUMNS = ('file', 'label', 'group', 'split', 'scope', 'dataset', 'source', 'member', 'sha256')
KNOWN = {'hello': 'HELLO', 'night': 'NIGHT', 'thank you': 'THANKS', 'thankyou': 'THANKS', 'today': 'TODAY'}
CLOSE = ('good morning', 'good night', 'tonight', 'tomorrow', 'yesterday', 'evening', 'afternoon',
         'morning', 'good evening', 'welcome', 'goodbye', 'stop', 'sorry', 'please', 'day', 'midnight')


def fetch(url, offset, count, path):
    suffix = '&' if '?' in url else '?'
    subprocess.run(['curl', '-fLsS', '--retry', '2', '--max-time', '100', '-r',
                    f'{offset}-{offset + count - 1}', url + suffix + f'download=true&range={offset}',
                    '-o', str(path)], check=True)
    if path.stat().st_size != count:
        raise ValueError(f'Unexpected range response size for {path}')


def load_ranges(url, size, base, ranges, init=False):
    if init:
        with base.open('wb') as file:
            file.write(b'PAR1')
            file.truncate(size)
    temp = base.with_name(base.name + '.part')
    with base.open('r+b') as file:
        for offset, count in ranges:
            fetch(url, offset, count, temp)
            file.seek(offset)
            with temp.open('rb') as block:
                while payload := block.read(1024 * 1024):
                    file.write(payload)
    temp.unlink()


def bounds(column):
    return (column.dictionary_page_offset or column.data_page_offset, column.total_compressed_size)


def make_index(root, source):
    url, size, filename = (source[key] for key in ('url', 'size', 'filename'))
    base = root / filename
    footer = min(size - 4, 524288)
    load_ranges(url, size, base, [(size - footer, footer)], init=True)
    frame = pq.ParquetFile(base)
    ranges = []
    for index in range(frame.num_row_groups):
        meta = frame.metadata.row_group(index)
        columns = [bounds(meta.column(i)) for i in range(meta.num_columns)
                   if meta.column(i).path_in_schema.startswith('json.')]
        first = min(a for a, _ in columns)
        ranges.append((first, max(a + b for a, b in columns) - first))
    load_ranges(url, size, base, ranges)
    index = []
    for group in range(frame.num_row_groups):
        for offset, row in enumerate(frame.read_row_group(group, columns=['json']).to_pylist()):
            info = row['json'] or {}
            transcript = info.get('transcript') or {}
            index.append(dict(shard=filename, row_group=group, row=offset, text=transcript.get('text'),
                              license=info.get('license'), source=info.get('source'), project=info.get('project')))
    print(filename, len(index), flush=True)
    return index


def select(root, sources):
    with ThreadPoolExecutor(max_workers=6) as pool:
        items = [row for shard in pool.map(lambda source: make_index(root, source), sources) for row in shard]
    (root / 'index.json').write_text(json.dumps(items, indent=2) + '\n')
    for row in items:
        row['gloss'] = ' '.join((row['text'] or '').lower().replace('-', ' ').strip(' .!?').split())
    # The publisher's partial conversion is the declared sampling frame. Selection uses only
    # public metadata. One negative per exact gloss, with near-neighbors preferred.
    rights = [r for r in items if 'by-sa' in (r['license'] or '').lower() or 'sharealike' in (r['license'] or '').lower()]
    known = [{**r, 'label': KNOWN[r['gloss']]} for r in rights if r['gloss'] in KNOWN]
    nearest = {}
    for r in rights:
        if r['gloss'] in CLOSE:
            nearest.setdefault(r['gloss'], r)
    existing = set(nearest)
    filler = [r for r in rights if r['gloss'] and r['gloss'] not in KNOWN and r['gloss'] not in existing]
    for r in sorted(filler, key=lambda r: hashlib.sha256(r['gloss'].encode()).hexdigest()):
        if len(nearest) >= 36:
            break
        nearest.setdefault(r['gloss'], r)
    selected = known + [{**r, 'label': 'BACKGROUND'} for r in nearest.values()]
    if not selected:
        raise ValueError('No compatible per-item licence or exact corpus labels')
    (root / 'selection.json').write_text(json.dumps(selected, indent=2) + '\n')
    print('Locked Bridge rows:', len(known), 'known and', len(nearest), 'unsupported', flush=True)


def acquire(root, sources):
    selected = json.loads((root / 'selection.json').read_text())
    origins = {r['filename']: r for r in sources}
    jobs = {}
    for row in selected:
        jobs.setdefault((row['shard'], row['row_group']), []).append(row)

    # Each worker writes a different shard, so partial files never overlap.
    def shard(job):
        filename, groups = job
        source = origins[filename]
        base = root / filename
        frame = pq.ParquetFile(base)
        entries = []
        for group, rows in groups:
            meta = frame.metadata.row_group(group)
            step = next(bounds(meta.column(i)) for i in range(meta.num_columns)
                        if meta.column(i).path_in_schema == 'mp4')
            load_ranges(source['url'], source['size'], base, [step])
            videos = frame.read_row_group(group, columns=['mp4'])['mp4']
            for row in rows:
                name = f'bridge/{filename}-{group}-{row["row"]}.mp4'
                out = root / name
                out.write_bytes(videos[row['row']].as_py())
                entries.append(dict(file=name, label=row['label'], group='unreported', split='test',
                                    scope='v27-bridge-exact-gloss',dataset='bridge-isl',source=source['url'],
                                    member=f'{group}/{row["row"]}:{row["text"]}',
                                    sha256=hashlib.sha256(out.read_bytes()).hexdigest()))
            print(filename, group, len(rows), flush=True)
        return entries

    (root / 'bridge').mkdir(exist_ok=True)
    grouped = {filename: [(group, rows) for (f, group), rows in jobs.items() if f == filename]
               for filename in sorted({f for f, _ in jobs})}
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = [r for group in pool.map(shard, grouped.items()) for r in group]
    if len({r['sha256'] for r in result}) != len(result):
        raise ValueError('Duplicate records in fresh Bridge panel')
    with (root / 'manifest.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('select', 'acquire'))
    parser.add_argument('root', type=Path)
    parser.add_argument('parquet_index', type=Path)
    args = parser.parse_args()
    args.root.mkdir(exist_ok=True, parents=True)
    files = json.loads(args.parquet_index.read_text())['parquet_files']
    (select if args.action == 'select' else acquire)(args.root, files)
