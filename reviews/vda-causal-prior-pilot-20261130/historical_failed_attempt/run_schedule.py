"""Approved twelve conditions; stop on the first error,no silent retries."""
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
    verify_code()
    write(marker,dict(status='STARTED',phase=args.phase,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),remote_connections=0))
    outcomes=[]
    def execute(name,cmd):
        verify_code();started=time.perf_counter();print('START',name,flush=True)
        with (ROOT/'logs'/(name+'.log')).open('x',encoding='utf-8') as handle:
            result=subprocess.call(cmd,stdout=handle,stderr=subprocess.STDOUT,cwd=ROOT)
        row=dict(task=name,exit_code=result,seconds=time.perf_counter()-started);outcomes.append(row)
        write(ROOT/(args.phase.upper()+'_OUTCOMES.json'),outcomes);print('FINISHED',row,flush=True)
        if result:
            write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_FIRST_ERROR',phase=args.phase,outcomes=outcomes,
                reason='First engineering/model failure retained; no automatic retry or parameter changes.'))
            raise SystemExit(result)
    if args.phase=='baseline':
        first=p['schedule'][0]
        execute(first['window']+'__BASE',command('run_native.py',['--window',first['window'],'--arm','BASE']))
        write(ROOT/'BASELINE_COMPLETE.json',dict(status='COMPLETE',outcomes=outcomes));return
    if not (ROOT/'BASELINE_COMPLETE.json').exists() or (ROOT/'SCHEDULE_STOPPED.json').exists():raise RuntimeError('Initial baseline not admitted')
    execute('vda_causal_preflight',[sys.executable,'-B',str(ROOT/'predict_vda.py'),'--mode','preflight'])
    registry={}
    for window in p['windows']:
        registry[window['window']]={}
        for arm in ['VDA_SINGLE','VDA_STREAM']:
            if 'existing_vda' in window:
                folder=__import__('pathlib').Path(window['existing_vda'][arm]);prior=read(folder/'RECEIPT.json')
                frames=[]
                for row in prior['frames']:
                    i=int(row['index']);path=folder/f'{i:05d}.npz'
                    if sha(path)!=row['sha256'] or row['maximum_input_index']!=i:raise RuntimeError('Historical cache identity changed')
                    frames.append(dict(index=i,rgb_id=row['rgb_id'],path=str(path),sha256=row['sha256'],maximum_input_index=i,
                      mode='REUSED_SEALED',historical_seconds=row['seconds']))
                registry[window['window']][arm]=dict(status='COMPLETE_64',frames=frames,mode='REUSED_SEALED',source_receipt=str(folder/'RECEIPT.json'))
            else:
                execute(window['window']+'__infer_'+arm,[sys.executable,'-B',str(ROOT/'predict_vda.py'),'--mode','cache','--window',window['window'],'--arm',arm])
                registry[window['window']][arm]=read(ROOT/'cache'/window['window']/arm/'RECEIPT.json')
    write(ROOT/'CACHE_REGISTRY.json',registry)
    write(ROOT/'PRIORS_COMPLETE.json',dict(status='COMPLETE',windows=4,arms=2,prior_frames=512,
        reused_day_frames=128,new_full_cache_frames=384,registry_sha256=sha(ROOT/'CACHE_REGISTRY.json'),GT_read=False))
    for row in p['schedule'][1:]:
        execute(row['window']+'__'+row['arm'],command('run_native.py',['--window',row['window'],'--arm',row['arm']]))
    write(ROOT/'SCHEDULE_COMPLETE.json',dict(status='COMPLETE',tracking_conditions=12,outcomes=outcomes,remote_connections=0))


if __name__=='__main__':main()
