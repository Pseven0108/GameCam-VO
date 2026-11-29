import importlib.util,json,pathlib,shutil,sys
from pilot_utils import *
def main():
    for name in ['candidate/src','candidate/scripts','candidate/outputs','predictions/leap','predictions/pi3','logs','results','toolchain/tmp','toolchain/cache','toolchain/build','review']:(ROOT/name).mkdir(parents=True,exist_ok=True)
    base=platform_path('D:/aaa/GameCam-VO-MPSFM-CONSISTENCY-CANDIDATE/candidate/scripts/runtime_local.py')
    s=base.read_text().replace("SOURCE=ROOT/'upstream/DROID-W'","SOURCE=pathlib.Path('/mnt/d/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W')")
    (ROOT/'candidate/scripts/runtime_local.py').write_text(s)
    ev=platform_path('D:/aaa/GameCam-VO-MODULE-SWEEP-20261128/candidate/src/evaluation.py')
    shutil.copyfile(ev,ROOT/'candidate/src/evaluation.py')
    files={p for p in ROOT.rglob('*.py')}|{ROOT/'PROTOCOL.json',DATA/'INPUT_MANIFEST.json',LEAP_WEIGHT}
    files.update(LEAP.rglob('*.py'));files.add(LEAP/'configs/demo.yaml')
    upstream=platform_path('D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/upstream/DROID-W')
    files.update(p for p in upstream.rglob('*') if p.is_file() and '.git' not in p.parts and p.suffix in {'.py','.cu','.cpp','.h','.yaml'})
    files.update(rgb_paths())
    for kind in ['depth','features']:
        receipt=json.loads((CACHE/f'{kind}_RECEIPT_064.json').read_text())
        files.add(CACHE/f'{kind}_RECEIPT_064.json')
        for r in receipt['records']:
            p=CACHE/kind/f'{r["index"]:05d}.npz'
            if sha(p)!=r['sha256']:raise RuntimeError('Old prior identity mismatch')
            files.add(p)
    for p in ['D:/aaa/GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth','D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml','D:/aaa/external_models/pi3mos_task008_weights/pi3mos_official.pth']:
        files.add(platform_path(p))
    pi3src=platform_path('D:/aaa/external_models/Pi3MOS-SLAM_TASK008_FRESH')
    files.update(pi3src.rglob('*.py'))
    refs=json.loads((PI3_OLD/'PREDICTION_SHA256.json').read_text())
    oldmanifest=json.loads(platform_path('D:/aaa/GameCam-VO-TASK010-A/experiments/TASK010-A/private/DATA_MANIFEST.json').read_text())
    ds=next(d for d in oldmanifest if d['name']=='day004_holdout')
    newmanifest=manifest()
    for old,new in zip(ds['rgb_manifest'],newmanifest['frames'][:32]):
        if old['rgb_id']!=new['rgb_id'] or old['sha256']!=new['sha256']:raise RuntimeError('Prior RGB identity mismatch')
    for name,h in refs.items():
        p=PI3_OLD/name
        if sha(p)!=h:raise RuntimeError('Pi3 cache changed')
        files.add(p)
    rows=[dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(files,key=str)]
    write(ROOT/'INPUT_LOCK.json',dict(status='FROZEN_BEFORE_NEW_GPU',files=rows,protocol_sha256=sha(ROOT/'PROTOCOL.json'),original_extension_expected_sha256='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc'))
    print('LOCKED',len(rows),'files',flush=True)
if __name__=='__main__':main()
