"""Explicit installation step; runtime never downloads a model or contacts a cloud."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,help='Use a previously downloaded archive for fully offline installation')
    a=p.parse_args()
    manifest=json.loads((ROOT/'models/manifest.json').read_text(encoding='utf-8'))
    target=ROOT/'models'/manifest['name']
    if (target/'am/final.mdl').is_file():
        print('Local model already installed: '+manifest['name'])
        return
    with tempfile.TemporaryDirectory() as temp:
        archive=a.archive
        if archive is None:
            archive=Path(temp)/'model.zip'
            # Small ranged requests avoid stalled large transfers. Four workers
            # suffice on a Pi and keep installation memory bounded.
            size=manifest['archive_size_bytes']
            chunk=65536
            def fetch(i):
                start=i*chunk
                end=min(start+chunk,size)-1
                request=urllib.request.Request(manifest['url'],headers={'Range':f'bytes={start}-{end}'})
                last=None
                for trial in range(4):
                    try:
                        with urllib.request.urlopen(request,timeout=30) as r:
                            data=r.read(chunk+1)
                            if r.status!=206 or len(data)!=end-start+1:
                                raise ValueError('Server did not return the requested model range')
                        return data
                    except Exception as error:
                        last=error
                raise RuntimeError(f'Model range {i} failed') from last
            with archive.open('wb') as stream, ThreadPoolExecutor(max_workers=4) as pool:
                # map yields chunks in order. The complete archive is never
                # held in memory alongside the loaded ASR model.
                total=(size+chunk-1)//chunk
                for batch in range(0,total,32):
                    for data in pool.map(fetch,range(batch,min(batch+32,total))):
                        stream.write(data)
        checksum=hashlib.sha256()
        with archive.open('rb') as source:
            for data in iter(lambda:source.read(1024*1024),b''):
                checksum.update(data)
        digest=checksum.hexdigest()
        if digest!=manifest['sha256']:
            raise ValueError('Model archive SHA-256 mismatch; refusing extraction')
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                resolved=(ROOT/'models'/item.filename).resolve()
                if not resolved.is_relative_to((ROOT/'models').resolve()):
                    raise ValueError('Unsafe archive path')
            z.extractall(ROOT/'models')
    if not (target/'am/final.mdl').is_file():
        raise RuntimeError('Archive did not contain the expected Hindi model')
    print('Installed local Hindi model, SHA-256 matched: '+digest)

if __name__=='__main__':
    main()
