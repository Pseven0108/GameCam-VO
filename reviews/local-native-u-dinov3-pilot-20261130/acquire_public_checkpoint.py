"""Fetch a public research redistribution; verify exact upstream identity."""
import datetime
import pathlib
import shutil
import subprocess
import requests
import time
from dinov3_utils import ROOT, sha, write

REV = '9770b7b980fa1875c8e6d65f226c615c0ce908a8'
COMMIT = '6876159a11b4df116f30f667f8c9888617df0751'
NAME = 'dinov3_vits16_pretrain_lvd1689m-08c60483.pth'
HASH = '08c60483bc63c04f533611e34bf70b120eedb7240f469bc16e9e20bf344b941d'
SIZE = 86531063
URL = f'https://huggingface.co/nyu-visionx/RAEv2-models/resolve/{REV}/encoders/dinov3/{NAME}'

def main():
    repo = ROOT/'upstream/dinov3'
    assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip() == COMMIT
    assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain'],text=True).strip()
    license_text = (repo/'LICENSE.md').read_text(encoding='utf-8')
    assert 'Redistribution and Use' in license_text and 'DINOv3 License' in license_text
    shutil.copy2(repo/'LICENSE.md',ROOT/'weights/DINOV3_LICENSE.md')
    target = ROOT/'weights'/NAME
    if not target.exists():
        partial=target.with_suffix('.download')
        # Fresh public redirect avoids stale CDN URLs cached by network proxies.
        with requests.get(URL+'?download=true&cache_bust='+str(int(time.time())),stream=True,timeout=(15,45),proxies={'https':'http://127.0.0.1:7897'}) as response:
            response.raise_for_status()
            with partial.open('xb') as handle:
                for block in response.iter_content(1024**2): handle.write(block)
        assert partial.stat().st_size==SIZE and sha(partial)==HASH, 'Asset identity mismatch'
        partial.replace(target)
    assert target.stat().st_size==SIZE and sha(target)==HASH
    write(ROOT/'results/DINOV3_SOURCE.json',dict(status='IDENTITY_VERIFIED',
        repository='https://github.com/facebookresearch/dinov3',commit=COMMIT,
        source='Public NYU VisionX redistribution of original Meta checkpoint',
        redistribution_repository='nyu-visionx/RAEv2-models',revision=REV,
        checkpoint=str(target),bytes=SIZE,sha256=HASH,
        identity_basis='Redistributor LFS full hash; official filename hash prefix; matching full hash reported by approved downloader in official issue 63 (not an official Meta full-hash attestation)',
        license_file='weights/DINOV3_LICENSE.md',license_sha256=sha(repo/'LICENSE.md'),
        use='Local scientific research; original license retained; weights excluded from publication',
        downloaded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),remote_connections=0))
    print('PUBLIC_CHECKPOINT_IDENTITY_VERIFIED',SIZE,HASH,flush=True)

if __name__=='__main__':
    try: main()
    except requests.RequestException as error:
        print('PUBLIC_DOWNLOAD_NETWORK_ERROR',type(error).__name__,flush=True)
        raise SystemExit(2)
