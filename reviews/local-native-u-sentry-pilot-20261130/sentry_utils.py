"""Private local experiment paths. No server control or remote execution."""
import hashlib,json,os,pathlib,shutil
ROOT=pathlib.Path(__file__).resolve().parent
EXT_SHA='de87a5bc8167634b0aa0986fac02782ebcaa5a9a0793ed388562168bfddfe1fc'
def path(v):
    s=str(v).replace('\\','/')
    return pathlib.Path('/mnt/d/'+s[3:] if os.name!='nt' and s[:3].lower()=='d:/' else s)
def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
def write(p,x):
    p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name(p.name+'.tmp');t.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8');t.replace(p)
def plan():return read(ROOT/'PROTOCOL.json')
def window(n):return next(w for w in plan()['windows'] if w['window']==n)
def manifest(n):return read(path(window(n)['data'])/'INPUT_MANIFEST.json')
def run_id(n,s,a):return f'{n}__seed{s}__{a}'
def verify_lock(execution=False):
    lock=read(ROOT/'INPUT_LOCK.json')
    for r in lock['files']:
        p=path(r['path'])
        if not p.is_file() or p.stat().st_size!=r['bytes'] or sha(p)!=r['sha256']:raise RuntimeError('Protected input drift: '+str(p))
    if execution:
        lock=read(ROOT/'EXECUTION_CODE_LOCK.json')
        assert lock['protocol_sha256']==sha(ROOT/'PROTOCOL.json')
        for r in lock['files']:assert sha(ROOT/r['path'])==r['sha256'],r['path']
    assert shutil.disk_usage(ROOT).free>10*1024**3,'D: disk floor'
