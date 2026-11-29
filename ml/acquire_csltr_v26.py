"""Acquire a small CC BY CSLTR reference/stress panel by CRC-checked ZIP ranges."""
import argparse
import struct
import tempfile
import zipfile
import zlib
from pathlib import Path

from acquire_include import fetch
from acquire_v26 import hashed,save_table

URL=('https://data.mendeley.com/public-files/datasets/kcmpdxky7p/files/'
     'c14c8953-be53-4c7a-85d5-5bcd7e79d86e/file_downloaded')
SIZE=8905822924
TAIL=4194304
SENTENCES=('bring water for me','can you repeat that please','comb your hair','he came by train')


def run(output, tail):
    output.mkdir(parents=True,exist_ok=True)
    footer=tail.read_bytes() if tail else fetch(URL,SIZE-TAIL,TAIL)
    if len(footer)!=TAIL:raise ValueError('Unexpected CSLTR ZIP footer size')
    with tempfile.TemporaryDirectory() as work:
        sparse=Path(work)/'sparse.zip'
        with sparse.open('wb') as f:
            f.seek(SIZE-TAIL);f.write(footer)
        rows=[]
        with zipfile.ZipFile(sparse) as archive:
            entries=sorted(archive.infolist(),key=lambda item:item.header_offset)
            selected=[]
            for sentence in SENTENCES:
                subset=[item for item in entries if Path(item.filename).parent.name==sentence
                      and item.filename.lower().endswith('.mp4') and '/Videos_Sentence_Level/' in item.filename]
                selected.append(min(subset,key=lambda item:item.filename))
            selected.extend(item for item in entries if '/Frames_Word_Level/TODAY/' in item.filename
                             and item.filename.lower().endswith('.jpg'))
            for item in selected:
                start=item.header_offset
                end=min((i.header_offset for i in entries if i.header_offset>start),default=archive.start_dir)
                kind='sentence-stress' if item.filename.lower().endswith('.mp4') else 'still-gloss-reference'
                path=Path(kind)/Path(item.filename).name
                local=output/path;local.parent.mkdir(exist_ok=True)
                if local.exists():
                    payload=local.read_bytes()
                else:
                    data=fetch(URL,start,end-start)
                    if data[:4]!=b'PK\x03\x04':
                        raise ValueError(f'Bad CSLTR ZIP header for {item.filename}')
                    name_size,extra_size=struct.unpack_from('<HH',data,26)
                    offset=30+name_size+extra_size
                    payload=data[offset:offset+item.compress_size]
                    if item.compress_type==zipfile.ZIP_DEFLATED:
                        payload=zlib.decompress(payload,-15)
                    elif item.compress_type!=zipfile.ZIP_STORED:
                        raise ValueError('Unsupported ZIP compression')
                if len(payload)!=item.file_size or zlib.crc32(payload)!=item.CRC:
                    raise ValueError(f'Bad CSLTR ZIP CRC for {item.filename}')
                if not local.exists():
                    local.write_bytes(payload)
                rows.append(dict(file=str(path),label='BACKGROUND' if kind=='sentence-stress' else 'TODAY',group='unverified',
                    split='test',scope=kind,dataset='csltr',source=URL,member=item.filename,sha256=hashed(local)))
    save_table(output/'provenance.csv',rows)
    save_table(output/'manifest.csv',[r for r in rows if r['scope']=='sentence-stress'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path);p.add_argument('--tail',type=Path)
    args=p.parse_args();run(args.output,args.tail)
