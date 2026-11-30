"""Twelve authorized tracking conditions; preserve first failure without retry."""
import argparse
import datetime
import subprocess
import sys
import time
from common import ROOT,plan,read,write,sha,verify_lock
from run_wsl import command


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['baseline','remaining'],required=True);args=parser.parse_args()
    marker=ROOT/(args.phase.upper()+'_START.json')
    if marker.exists():raise RuntimeError('One-shot phase already started')
    verify_lock();p=plan()
    if read(ROOT/'results/CPU_TESTS.json')['status']!='PASS':raise RuntimeError('CPU checks missing')
    lock=ROOT/'EXECUTION_CODE_LOCK.json'
    if not lock.exists():write(lock,dict(files=[dict(path=f.name,sha256=sha(f)) for f in sorted(ROOT.glob('*.py'))],protocol_sha256=sha(ROOT/'PROTOCOL.json')))
    code=read(lock)
    def verify_code():
        if sha(ROOT/'PROTOCOL.json')!=code['protocol_sha256']:raise RuntimeError('Protocol drift')
        for row in code['files']:
            if sha(ROOT/row['path'])!=row['sha256']:raise RuntimeError('Execution source changed')
    verify_code();write(marker,dict(status='STARTED',phase=args.phase,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),remote_connections=0))
    outcomes=[]
    def execute(name,cmd):
        verify_code();started=time.perf_counter();print('START',name,flush=True)
        with (ROOT/'logs'/(name+'.log')).open('x',encoding='utf-8') as handle:result=subprocess.call(cmd,stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT)
        row=dict(task=name,exit_code=result,seconds=time.perf_counter()-started);outcomes.append(row)
        write(ROOT/(args.phase.upper()+'_OUTCOMES.json'),outcomes);print('FINISHED',row,flush=True)
        if result:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',phase=args.phase,outcomes=outcomes,
              unstarted_tracking=[r for r in p['schedule'] if not (ROOT/'outputs'/(r['window']+'__'+r['arm']+'_seed43_001')/'COMPLETE.json').exists()],
              reason='First error retained,no automatic retry or scientific parameter change.'))
            raise SystemExit(result)
    if args.phase=='baseline':
        execute('moge_single_image_smoke',[sys.executable,'-B',str(ROOT/'predict_moge.py'),'--mode','smoke'])
        first=p['schedule'][0];execute(first['window']+'__BASE',command('run_native.py',['--window',first['window'],'--arm','BASE']))
        write(ROOT/'BASELINE_COMPLETE.json',dict(status='COMPLETE',outcomes=outcomes));return
    if not (ROOT/'BASELINE_COMPLETE.json').exists() or (ROOT/'SCHEDULE_STOPPED.json').exists():raise RuntimeError('Baseline not admitted')
    registry={}
    for w in p['windows']:
        execute(w['window']+'__infer_moge',[sys.executable,'-B',str(ROOT/'predict_moge.py'),'--mode','cache','--window',w['window']])
        registry[w['window']]={arm:read(ROOT/'cache'/w['window']/arm/'RECEIPT.json') for arm in ['BASE_COMMON','MOGE_COMMON']}
    write(ROOT/'CACHE_REGISTRY.json',registry)
    write(ROOT/'PRIORS_COMPLETE.json',dict(status='COMPLETE',windows=4,raw_prior_frames=256,derived_input_frames=512,
      smoke_frames_reused=1,GT_read=False,registry_sha256=sha(ROOT/'CACHE_REGISTRY.json')))
    for row in p['schedule'][1:]:execute(row['window']+'__'+row['arm'],command('run_native.py',['--window',row['window'],'--arm',row['arm']]))
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',tracking_conditions=12,outcomes=outcomes,remote_connections=0))


if __name__=='__main__':main()
