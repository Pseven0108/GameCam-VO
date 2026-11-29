"""Seal actual runtime inputs separately from historical protection."""
import json
from pathlib import Path
from common import ROOT,TASK,CROSS,sha,put

def main():
    files={}
    for e in json.loads((CROSS/'candidate/reports/RUN_INPUT_FREEZE_v2.json').read_text())['files']:
        p=Path(e['path'])
        if p.suffix.lower() in {'.so','.pth','.pt','.ckpt','.safetensors'}:
            assert p.stat().st_size==e['bytes'] and sha(p)==e['sha256'];files[str(p)]=e
    paths=[]
    for base in [TASK/'src',TASK/'scripts',TASK/'configs',ROOT/'upstream/DROID-W']:
        paths.extend(p for p in base.rglob('*') if p.is_file())
    paths.extend(ROOT/n for n in ['run_wsl.py','observed_entry.py','run_study.py'])
    paths.append(ROOT.parent/'GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml')
    for w in json.loads((TASK/'configs/PROTOCOL.json').read_text())['windows']:
        paths.append(Path(w['data_root'])/'INPUT_MANIFEST.json')
        paths.extend((Path(w['data_root'])/'rgb').glob('*.jpg'))
        paths.extend((Path(w['cache_root'])/f'{mode}_RECEIPT_064.json') for mode in ['depth','features'])
    for p in paths:files[str(p)]=dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
    put(TASK/'reports/RUN_INPUT_FREEZE_v2.json',dict(files=list(files.values()),GT_excluded=True,model_forwards=0))
    print(json.dumps(dict(runtime_inputs=len(files),sealed=True)))

if __name__=='__main__':main()
