"""Bounded network retries for a public file, preserving verified chunks."""
import concurrent.futures
import pathlib
import time
import requests
from acquire_public_checkpoint import NAME,REV,HASH,SIZE
from dinov3_utils import ROOT,sha,write
URL=f'https://huggingface.co/nyu-visionx/RAEv2-models/resolve/{REV}/encoders/dinov3/{NAME}'
PARTS=ROOT/'weights/download_parts';PARTS.mkdir(exist_ok=True)
CHUNK=4*1024**2

def fetch(index):
    first=index*CHUNK;last=min(SIZE,(index+1)*CHUNK)-1
    target=PARTS/f'{index:03d}.part';expected=last-first+1
    if target.exists() and target.stat().st_size==expected:return dict(index=index,status='CACHED')
    errors=[]
    for attempt in range(6):
        try:
            with requests.get(URL+'?download=true&part='+str(index)+'&a='+str(attempt),headers={'Range':f'bytes={first}-{last}'},
                              timeout=(10,25),stream=True) as response:
                response.raise_for_status()
                if response.status_code!=206 or response.headers.get('Content-Range')!=f'bytes {first}-{last}/{SIZE}':
                    errors.append('RANGE_RESPONSE_MISMATCH');continue
                partial=target.with_suffix('.partial')
                with partial.open('wb') as handle:
                    for block in response.iter_content(256*1024):handle.write(block)
                if partial.stat().st_size!=expected:
                    errors.append('PARTIAL_SIZE');continue
                partial.replace(target)
                print('PUBLIC_CHUNK',index,'COMPLETE',expected,flush=True)
                return dict(index=index,status='COMPLETE',errors=errors)
        except requests.RequestException as e:errors.append(type(e).__name__)
    return dict(index=index,status='FAILED_NETWORK',errors=errors)

def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(fetch,range((SIZE+CHUNK-1)//CHUNK)))
    write(ROOT/'results/PUBLIC_RANGE_DOWNLOAD.json',dict(parts=rows))
    if any(r['status']=='FAILED_NETWORK' for r in rows):
        print('PUBLIC_RANGE_INCOMPLETE',sum(r['status']!='FAILED_NETWORK' for r in rows),'of',len(rows),flush=True);return
    tmp=ROOT/'weights'/(NAME+'.assembled')
    with tmp.open('wb') as output:
        for i in range(len(rows)):
            with (PARTS/f'{i:03d}.part').open('rb') as source:
                for block in iter(lambda:source.read(1024**2),b''):output.write(block)
    assert tmp.stat().st_size==SIZE and sha(tmp)==HASH,'Final checkpoint identity mismatch'
    tmp.replace(ROOT/'weights'/NAME)
    print('PUBLIC_RANGE_CHECKPOINT_VERIFIED',HASH,flush=True)
if __name__=='__main__':main()
