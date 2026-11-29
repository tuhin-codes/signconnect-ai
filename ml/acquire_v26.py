"""Acquire disjoint INCLUDE development media or untouched academic evaluation media."""
import argparse
import csv
import hashlib
import io
import re
import struct
import subprocess
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from acquire_final_v25 import BASE, SIZES, SPEC, fetch

ISL500_REVISION = 'bf1fc5a65ce5ccccdd25eba01f55558db2ccbf32'
ISL500_ROOT = f'https://huggingface.co/datasets/ISL500/ISL-DATA/resolve/{ISL500_REVISION}'
KNOWN = {'hello':'HELLO', 'night':'NIGHT', 'thankyou':'THANKS', 'today':'TODAY'}
NEGATIVES = ('goodmorning','goodnight','tomorrow','yesterday','tonight','washhands')
COLUMNS = ('file','label','group','split','scope','dataset','source','member','sha256')


def save_table(path, rows):
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=COLUMNS,lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def hashed(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def block(archive, name):
    """Conservative filename roll proxies, not published signer IDs."""
    number = int(re.search(r'MVI_(\d+)', Path(name).name, re.I)[1])
    if archive.startswith('Greetings'):
        if number >= 9900:
            return 'greetings-roll-99'
        return 'greetings-roll-low'
    return f'days-roll-{number//1000}xxx'


def include(root, excluded_paths, prefix):
    root.mkdir(parents=True,exist_ok=True)
    exclusions = []
    for path in excluded_paths:
        with path.open(newline='') as stream:
            exclusions.extend(csv.DictReader(stream))
    excluded={(row['archive'],row['archive_member']) for row in exclusions}
    hashes={row['sha256'] for row in exclusions}
    jobs=[]
    for archive, folders in SPEC.items():
        url=f'{BASE}/{archive}/content'
        offset=SIZES[archive]-524288
        table=zipfile.ZipFile(io.BytesIO(fetch(url,offset,524288)))
        members=table.infolist()
        for item in members:
            if not item.filename.lower().endswith(('.mov','.mp4')) or (archive,item.filename) in excluded:
                continue
            folder=Path(item.filename).parent.name
            if folder not in folders:
                continue
            cohort=block(archive,item.filename)
            # Entire rolls are held together. A reserved roll need not be a different person.
            split='validation' if cohort in ('greetings-roll-99','days-roll-9xxx') else 'train'
            local=str(Path(archive.removesuffix('.zip'))/folder/Path(item.filename).name)
            row=dict(file=local,label=folders[folder][0],group=cohort,split=split,scope='v26-development',
                     dataset='include',source=archive,member=item.filename,sha256='')
            pos=item.header_offset+offset
            next_pos=min((it.header_offset+offset for it in members if it.header_offset>item.header_offset),
                         default=table.start_dir+offset)
            jobs.append((row,url,item,pos,next_pos-pos))
    save_table(root/'selection.csv',[job[0] for job in jobs])

    def extract(job):
        row,url,item,start,length=job
        target=root/row['file']
        if not target.is_file():
            local=prefix/row['source'] if prefix else None
            if local and local.is_file() and local.stat().st_size >= start+length:
                with local.open('rb') as stream:
                    stream.seek(start)
                    blob=stream.read(length)
            else:
                blob=fetch(url,start,length)
            if blob[:4] != b'PK\x03\x04':
                raise ValueError(f'Invalid ZIP header for {target.name}')
            name_size,extra_size=struct.unpack_from('<HH',blob,26)
            data_start=30+name_size+extra_size
            data=blob[data_start:data_start+item.compress_size]
            if item.compress_type==zipfile.ZIP_DEFLATED:
                data=zlib.decompress(data,-15)
            elif item.compress_type!=zipfile.ZIP_STORED:
                raise ValueError('Unsupported ZIP compression')
            if len(data)!=item.file_size or zlib.crc32(data)!=item.CRC:
                raise ValueError(f'Invalid ZIP CRC for {target.name}')
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
        return {**row,'sha256':hashed(target)}

    rows=[]
    with ThreadPoolExecutor(max_workers=10) as pool:
        for row in pool.map(extract,jobs):
            if row['sha256'] in hashes:
                print('duplicate excluded:',row['file'],flush=True)
                continue
            hashes.add(row['sha256'])
            rows.append(row)
            print(row['split'],row['file'],flush=True)
    save_table(root/'manifest.csv',rows)


def isl500(root, listings):
    import json
    if not listings:
        listings=root.parent/'isl500-lists'
        listings.mkdir(parents=True,exist_ok=True)
        for index in range(1,16):
            group=f'User{index:03d}'
            target=listings/f'{group}.json'
            if not target.exists():
                api=f'https://huggingface.co/api/datasets/ISL500/ISL-DATA/tree/{ISL500_REVISION}/Videos/{group}?limit=1000'
                subprocess.run(['curl','-fLsS','--retry','2','--max-time','25',api,'-o',str(target)],check=True)
    root.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for listing in sorted(listings.glob('User*.json')):
        seen=set()
        for item in json.loads(listing.read_text()):
            name=Path(item['path']).name
            word=name.split('__')[0].lower()
            if (word not in KNOWN and word not in NEGATIVES) or not name.lower().endswith('.mp4'):
                continue
            if word in seen:
                raise ValueError(f'Unexpected multiple samples for {listing.stem}/{word}')
            seen.add(word)
            path=item['path']
            jobs.append(dict(file=f'{listing.stem}/{name}',label=KNOWN.get(word,'BACKGROUND'),group=listing.stem,
                             split='test',scope='v26-frozen-academic',dataset='isl500',source=ISL500_REVISION,
                             member=path,sha256=''))
        if seen != set(KNOWN)|set(NEGATIVES):
            raise ValueError(f'Missing frozen items for {listing.stem}: {(set(KNOWN)|set(NEGATIVES))-seen}')
    if len(jobs)!=150:
        raise ValueError(f'Expected 15 users with 10 clips each, got {len(jobs)}')
    save_table(root/'frozen-selection.csv',jobs)

    def download(row):
        local=root/row['file']
        if not local.is_file():
            local.parent.mkdir(parents=True,exist_ok=True)
            temp=local.with_suffix('.part')
            subprocess.run(['curl','-fLsS','--retry','2','--max-time','90',
                            f"{ISL500_ROOT}/{row['member']}",'-o',str(temp)],check=True)
            temp.replace(local)
        return {**row,'sha256':hashed(local)}

    with ThreadPoolExecutor(max_workers=10) as pool:
        rows=list(pool.map(download,jobs))
    if len({row['sha256'] for row in rows})!=len(rows):
        raise ValueError('Duplicate video found in the frozen ISL500 panel')
    save_table(root/'manifest.csv',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dataset',choices=('include','isl500'))
    parser.add_argument('root',type=Path)
    parser.add_argument('--exclude',type=Path,nargs='*',default=[])
    parser.add_argument('--prefix',type=Path)
    parser.add_argument('--listings',type=Path)
    args=parser.parse_args()
    if args.dataset=='include':
        include(args.root,args.exclude,args.prefix)
    else:
        isl500(args.root,args.listings)
