"""Serial own-model caching, assembly, then four independent native Tracker arms."""
import sys,pathlib,subprocess,json,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def execute(script,args,logname):
    with (TASK/'reports'/logname).open('x') as log:
        r=subprocess.run([sys.executable,'-X','utf8','-B',str(TASK/'scripts'/script),*args],stdout=log,stderr=subprocess.STDOUT)
    if r.returncode:raise SystemExit(r.returncode)
def main():
    for variant in ['single','stream','flip']:
        print('VDA_CACHE_START',variant,flush=True)
        execute('infer_vda.py',['--variant',variant],'VDA_'+variant.upper()+'_LOG.txt')
        print('VDA_CACHE_COMPLETE',variant,flush=True)
    execute('assemble_vda.py',[],'VDA_ASSEMBLY_LOG.txt')
    freeze=json.loads((TASK/'reports/RUN_INPUT_FREEZE_v2.json').read_text())
    extra=[TASK/'scripts/infer_vda.py',TASK/'scripts/assemble_vda.py',TASK/'reports/ASSET_vda.json',TASK/'prior_cache/vda/RECEIPT.json']
    extra+=list((TASK/'prior_cache/vda').glob('*.npz'))
    freeze['files'] += [dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in extra]
    (TASK/'reports/RUN_INPUT_FREEZE_VDA.json').open('x').write(json.dumps(freeze,indent=2)+'\n')
    print('VDA_TRACKER_START',flush=True)
    result=subprocess.run([sys.executable,'-X','utf8','-B',str(TASK/'scripts/run_batch.py'),'--freeze','RUN_INPUT_FREEZE_VDA.json',
        '--arms','VDA_SINGLE','VDA_STREAM','VDA_TTA','VDA_UNIFORM'])
    raise SystemExit(result.returncode)
if __name__=='__main__':main()
