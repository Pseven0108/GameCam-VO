"""Local-only pilot utilities. No network, model, CUDA or GT imports."""
import hashlib,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parent
def platform_path(p):
    s=str(p)
    if sys.platform=='win32': return pathlib.Path(s.replace('/mnt/d/','D:/'))
    return pathlib.Path(s.replace('D:/','/mnt/d/').replace('D:\\','/mnt/d/').replace('\\','/'))
DATA=platform_path('D:/aaa/GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/data/train_004_01658-01721')
CACHE=platform_path('D:/aaa/GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/cache/train_004_01658-01721')
LEAP=platform_path('D:/aaa/GameCam-VO-TASK009/external/LEAP-VO')
LEAP_WEIGHT=platform_path('D:/aaa/GameCam-VO-TASK009/external/weights/leap_kernel.pth')
PI3_OLD=platform_path('D:/aaa/GameCam-VO-TASK010-A/experiments/TASK010-A/outputs/pi3mos/day004_holdout')
def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
def write(p,x):
    p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def plan():return json.loads((ROOT/'PROTOCOL.json').read_text(encoding='utf-8'))
def manifest():return json.loads((DATA/'INPUT_MANIFEST.json').read_text())
def rgb_paths():return [DATA/'rgb'/r['filename'] for r in manifest()['frames']]
def verify_lock():
    lock=json.loads((ROOT/'INPUT_LOCK.json').read_text(encoding='utf-8'))
    for r in lock['files']:
        if sha(platform_path(r['path']))!=r['sha256']:raise RuntimeError('Protected input drift '+r['path'])
    return lock
