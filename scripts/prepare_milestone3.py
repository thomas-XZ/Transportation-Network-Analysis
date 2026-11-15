#!/usr/bin/env python3
"""Extract local handoff archives without tracking data or downloading raw feeds.

First download schedules.zip from the README's Drive link. This script can take
its external location with --schedules-zip; the default is in the ignored data
directory. Only known CSV/data members are extracted, never macOS metadata.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]


def digest_stream(stream):
    digest=hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
    return digest.digest()


def extract_member(archive,member,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(archive) as z:
        if target.is_file() and target.stat().st_size==z.getinfo(member).file_size:
            with z.open(member) as src,target.open('rb') as dst:
                # Same size alone does not prove a previous extraction completed.
                if digest_stream(src)==digest_stream(dst): return
        temporary=target.with_name(target.name+'.tmp')
        with z.open(member) as src,temporary.open('wb') as dst:
            shutil.copyfileobj(src,dst)
        temporary.replace(target)


def main(archive):
    data=ROOT/'data'/'processed'; directory=data/'schedules'
    for base,name in [(data,'census_tracts_2024.gpkg'),(data/'normalized_gtfs','trips.csv')]:
        extract_member(base/(name+'.zip'),name,base/name)
        print('Ready:',(base/name).relative_to(ROOT))
    with ZipFile(archive) as z:
        members=[n for n in z.namelist() if '__MACOSX' not in Path(n).parts and n.endswith('_connections.csv')]
    destinations={}
    for member in members:
        parts=Path(member).parts
        target=directory/('sunday_midnight' if 'sunday_midnight' in parts else '')/parts[-1]
        if target in destinations: raise ValueError(f'Ambiguous archive members: {target.name}')
        destinations[target]=member
    if sum(p.parent==directory for p in destinations)!=39 or sum(p.parent==directory/'sunday_midnight' for p in destinations)!=13:
        raise ValueError('Archive must contain 39 regular and 13 Sunday-midnight CSV files')
    for target,member in destinations.items(): extract_member(archive,member,target)
    print('Ready: 39 regular + 13 Sunday-midnight schedule CSV files')
    with archive.open('rb') as f: print('schedules.zip SHA256:',digest_stream(f).hex())
    print('Data remain local under the existing .gitignore rules.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--schedules-zip',type=Path,default=ROOT/'data'/'processed'/'schedules'/'schedules.zip')
    main(parser.parse_args().schedules_zip)
