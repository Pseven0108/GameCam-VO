"""Create this task's isolated inputs/provenance without changing shared assets."""
import hashlib,json,pathlib,shutil,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
TASK=ROOT/'candidate'
OLD=ROOT.parent/'GameCam-VO-MPSFM-CONSISTENCY-CANDIDATE'
SPLAT=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE'
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(8*1024**2),b''):h.update(c)
    return h.hexdigest()
def write(p,o):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf-8') as f:json.dump(o,f,indent=2,ensure_ascii=False)
def main():
    target=TASK/'reports/PROTECTION_BEFORE.json'
    if target.exists():raise FileExistsError(target)
    selected=[]
    for base in [OLD/'candidate/src',OLD/'candidate/scripts',OLD/'candidate/configs',
                 SPLAT/'candidate/src',SPLAT/'candidate/scripts',SPLAT/'candidate/configs',
                 OLD/'upstream/DROID-W',ROOT.parent/'GameCam-VO-TASK011B/experiments/TASK011B/configs']:
        selected.extend(p for p in base.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for arm in ['BASE','A5','CONSISTENCY_A5','UNIFORM_A5']:
        selected.extend((OLD/'candidate/outputs'/f'{arm}_001'/n) for n in ['COMPLETE.json','trajectory.npz','keyframe_state.npz'])
    selected.extend((ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W'/n) for n in [
        'weights/droid.pth','torch_home/hub/checkpoints/metric_depth_vit_large_800k.pth',
        'torch_home/hub/checkpoints/dinov2_reg_small_finetuned.pth'])
    selected.extend(p for p in (SPLAT/'candidate/cache/train_004_01658-01721').rglob('*') if p.is_file())
    selected.extend(p for p in (SPLAT/'candidate/data/train_004_01658-01721').rglob('*') if p.is_file())
    rows=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(set(selected))]
    write(target,dict(files=rows,remote_access=False,protect_live_outputs=False))
    shutil.copytree(OLD/'upstream/DROID-W',ROOT/'upstream/DROID-W')
    shutil.copytree(SPLAT/'upstream/DROID-Splat',ROOT/'upstream/DROID-Splat',ignore=shutil.ignore_patterns('.git'))
    for name in ['runtime_local.py','run_arm.py','run_wsl.py']:
        s=(OLD/'candidate/scripts'/name).read_text()
        s=s.replace('GameCam-VO-MPSFM-CONSISTENCY-CANDIDATE','GameCam-VO-MODULE-SWEEP-20261128')
        (TASK/'scripts'/name).write_text(s,encoding='utf-8')
    for name in ['evaluation.py','endpoint_check.py']:
        shutil.copyfile(OLD/'candidate/src'/name,TASK/'src'/name)
    revisions={}
    for name in ['UniDepth','HI-SLAM2','Video-Depth-Anything']:
        p=ROOT/'upstream'/name
        revisions[name]=subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
    write(TASK/'reports/SOURCE_REVISIONS.json',dict(revisions=revisions,
        DROID_W='c3414af6047d06bafc1a6645d09f23247f3b2cdc',
        DROID_Splat='f0cb0316e1ee7f88f8a63c37a6fe19dd623e6eb2'))
    print(json.dumps(dict(protected_files=len(rows),revisions=revisions)))
if __name__=='__main__':main()
