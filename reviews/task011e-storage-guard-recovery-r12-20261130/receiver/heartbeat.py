"""Independent heartbeat: never blocked by file transfer or decompression."""
import argparse,json,os,pathlib,time
import psutil
from transport import atomic,remote
def main(target,owner_pid,owner_started,folder):
    from receiver_progress import progress
    while psutil.pid_exists(owner_pid):
        try:
            if abs(psutil.Process(owner_pid).create_time()-owner_started)>1:break
            actual_progress=progress(folder,target)
            code=r'''from pathlib import Path
import json,os,time
task=Path(TASK);identity=json.loads((task/'configs/ATTEMPT_IDENTITY.json').read_text())
assert identity['attempt_id']==__ATTEMPT__
value=dict(attempt_id=__ATTEMPT__,receiver_id=__RECEIVER__,local_archive=__LOCAL__,when_unix=time.time(),shutdown_authorized=False,archive_progress=__PROGRESS__)
p=task/('ARCHIVE_RECEIVER.'+__RECEIVER__+'.partial');p.write_text(json.dumps(value)+'\n');os.replace(p,task/'ARCHIVE_RECEIVER.json')
print(json.dumps(value))
'''.replace('Path(TASK)','Path('+repr(target['remote_task'])+')').replace('__ATTEMPT__',repr(target['attempt_id'])).replace('__RECEIVER__',repr(target['receiver_id'])).replace('__LOCAL__',repr(target['local_archive'])).replace('__PROGRESS__',repr(actual_progress))
            # Keep literal filenames intact after inserting placeholders.
            value=json.loads(remote(code,timeout=25));value['local_written_unix']=time.time();atomic(folder/'HEARTBEAT.json',value)
        except Exception as e:atomic(folder/'HEARTBEAT_LAST_ERROR.json',dict(when_unix=time.time(),type=type(e).__name__,error=str(e)))
        time.sleep(10)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--target',required=True);p.add_argument('--owner',type=int,required=True);p.add_argument('--started',type=float,required=True);p.add_argument('--folder',required=True);a=p.parse_args()
    main(json.loads(pathlib.Path(a.target).read_text()),a.owner,a.started,pathlib.Path(a.folder))
