"""One bounded archive worker and independent heartbeat, no GPU job launching."""
import argparse,ctypes,datetime,hashlib,json,os,pathlib,subprocess,sys,time,uuid
import psutil
from transport import BASE,atomic,remote
from network_recovery import inspect_with_reconnect

def worker_start(pid):
    try:return psutil.Process(pid).create_time()
    except psutil.Error:return 0.0
def inspect(target):
    code=r'''from pathlib import Path
import json,sys,shutil
task=Path(TASK);sys.path.insert(0,str(task))
from archive_contract import archive_lock,pending_candidates
with archive_lock(task):items=pending_candidates(task,limit=1)
print(json.dumps(dict(candidates=items,batch_stopped=(task/'BATCH_STOPPED.json').exists(),batch_complete=(task/'BATCH_TERMINAL.json').exists(),free_bytes=shutil.disk_usage(task).free)))
'''.replace('Path(TASK)','Path('+repr(target['remote_task'])+')')
    return json.loads(remote(code,timeout=20))
def main(path):
    target=json.loads(path.read_text());folder=BASE/'receiver_runs'/target['receiver_id'];folder.mkdir(parents=True,exist_ok=False)
    atomic(folder/'SERVICE.json',dict(pid=os.getpid(),started_unix=time.time(),target=target))
    if os.name=='nt':ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    log=(folder/'heartbeat.log').open('wb')
    heartbeat=subprocess.Popen([sys.executable,'-B',str(BASE/'heartbeat.py'),'--target',str(path),'--owner',str(os.getpid()),'--started',str(psutil.Process().create_time()),'--folder',str(folder)],stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    completed=0
    def network_event(value):
        with (folder/'CONNECTION_EVENTS.jsonl').open('a',encoding='utf-8') as f:
            f.write(json.dumps(dict(value,when_unix=time.time()))+'\n');f.flush();os.fsync(f.fileno())
    try:
        while True:
            if heartbeat.poll() is not None:raise RuntimeError('Heartbeat process exited; stop receiver safely')
            state=inspect_with_reconnect(lambda:inspect(target),network_event)
            atomic(folder/'PROGRESS.json',dict(state,when_unix=time.time(),completed=completed))
            atomic(BASE/('RECEIVER_'+target['label']+'_PROGRESS.json'),dict(state,when_unix=time.time(),completed=completed,local_free_bytes=psutil.disk_usage(target['local_archive']).free))
            if not state['candidates']:
                if state['batch_stopped'] or state['batch_complete']:
                    atomic(folder/'DRAINED.json',dict(when_unix=time.time(),completed=completed));return
                time.sleep(3);continue
            item=state['candidates'][0];key=hashlib.sha256(item['path'].encode()).hexdigest()
            success=False
            for attempt in range(1,4):
                # Wait for local pressure without attempting an unbounded allocation.
                while psutil.virtual_memory().available<768*1024**2:time.sleep(3)
                stem=folder/(key+'.'+str(attempt)+'.'+str(time.time_ns()));itemfile=pathlib.Path(str(stem)+'.item.json');atomic(itemfile,item)
                receipt=pathlib.Path(str(stem)+'.receipt.json');out=pathlib.Path(str(stem)+'.worker.log')
                with out.open('wb') as f:
                    child=subprocess.Popen([sys.executable,'-B',str(BASE/'archive_worker.py'),'--target',str(path),'--item',str(itemfile),'--receipt',str(receipt)],stdout=f,stderr=f,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                    atomic(folder/'ACTIVE_TRANSFER.json',dict(status='ACTIVE',completed_files=completed,
                        active_path=item['path'],active_attempt=attempt,expected_bytes=item['bytes'],
                        worker_pid=child.pid,worker_started=worker_start(child.pid),
                        download_path=str(pathlib.Path(target['local_archive'])/'transfer_tmp'/(key+'.r6_'+str(child.pid)+'.download.partial'))))
                    peak=0
                    while child.poll() is None:
                        try:peak=max(peak,psutil.Process(child.pid).memory_info().rss)
                        except psutil.Error:pass
                        time.sleep(.5)
                result=json.loads(receipt.read_text()) if receipt.exists() else dict(status='FAIL',type='WorkerExit',error=str(child.returncode))
                atomic(pathlib.Path(str(stem)+'.usage.json'),dict(peak_rss_bytes=peak,exit_code=child.returncode,attempt=attempt))
                if child.returncode==0 and result.get('result',{}).get('status')=='BUSY_PRESERVED':
                    # A verified copy does not imply space was reclaimed. Do not
                    # manufacture completed-file progress while a reader is live.
                    atomic(folder/'ACTIVE_TRANSFER.json',dict(status='IDLE',completed_files=completed))
                    network_event(dict(event='SOURCE_BUSY_PRESERVED',path=item['path'],research_job_restarted=False))
                    time.sleep(3);success=True;break
                if child.returncode==0 and result['status']=='PASS':
                    completed+=1;success=True
                    atomic(folder/'ACTIVE_TRANSFER.json',dict(status='IDLE',completed_files=completed))
                    break
                atomic(folder/'ACTIVE_TRANSFER.json',dict(status='IDLE',completed_files=completed))
                transient=result.get('type') in ('MemoryError','TimeoutExpired','OSError','ConnectionError') or (result.get('type')=='RuntimeError' and result.get('error','').startswith(('SSH operation exit','Transfer failed')))
                if not transient:break
                time.sleep(3*attempt)
            if not success:raise RuntimeError('Archive worker failed safely: '+json.dumps(result))
    except BaseException as e:
        atomic(folder/'FAILURE.json',dict(when_unix=time.time(),type=type(e).__name__,error=str(e)));raise
    finally:
        heartbeat.terminate();heartbeat.wait(timeout=10);log.close()
        if os.name=='nt':ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--target',required=True);a=p.parse_args();main(pathlib.Path(a.target).resolve())
