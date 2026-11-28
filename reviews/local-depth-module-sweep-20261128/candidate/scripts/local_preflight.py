"""Freeze this isolated pilot's actual inputs without reading offline GT values."""
import hashlib,json,pathlib,shutil
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
def main():
    out=TASK/'reports/RUN_INPUT_FREEZE_v2.json'
    if out.exists():raise FileExistsError(out)
    if shutil.disk_usage(ROOT).free<15*1024**3:raise RuntimeError('Local storage gate')
    previous=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate'
    files=list((TASK/'scripts').glob('*.py'))+list((TASK/'src').glob('*.py'))+[TASK/'configs/PROTOCOL.json']
    files+=list((previous/'data/train_004_01658-01721/rgb').glob('*.jpg'))
    files+=[previous/'data/train_004_01658-01721/INPUT_MANIFEST.json']
    files+=list((previous/'cache/train_004_01658-01721').rglob('*.npz'))
    files+=list((previous/'cache/train_004_01658-01721').glob('*RECEIPT_064.json'))
    files += [ROOT.parent/'GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml',
        ROOT.parent/'GameCam-VO-TASK011B/experiments/TASK011B/CADP_DR_EXPERIMENTAL_BRANCH/controller.py',
        ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth',
        ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/toolchain/build/a5_sm120_001/local_a5_splat_c3414af6.so']
    records=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(set(files))]
    out.write_text(json.dumps(dict(protocol_sha256=sha(TASK/'configs/PROTOCOL.json'),files=records),indent=2)+'\n')
    print('FROZEN_INPUTS',len(records),'FREE_GIB',shutil.disk_usage(ROOT).free/1024**3)
if __name__=='__main__':main()
