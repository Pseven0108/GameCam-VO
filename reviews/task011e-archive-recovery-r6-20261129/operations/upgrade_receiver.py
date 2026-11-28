"""Add per-worker real progress to the independent R6 archive heartbeat."""
import ast
import pathlib

BASE = pathlib.Path(__file__).resolve().parent


def update(name, old, new, count=1):
    p = BASE / name
    s = p.read_text()
    if s.count(old) != count:
        raise RuntimeError('Unexpected source: ' + name + ' ' + repr(old))
    p.write_text(s.replace(old, new))


update('archive_worker.py', ".r5_'", ".r6_'")
update('receiver_service.py', '                    peak=0', '''                    atomic(folder/'ACTIVE_TRANSFER.json',dict(status='ACTIVE',completed_files=completed,
                        active_path=item['path'],active_attempt=attempt,expected_bytes=item['bytes'],
                        worker_pid=child.pid,worker_started=psutil.Process(child.pid).create_time(),
                        download_path=str(pathlib.Path(target['local_archive'])/'transfer_tmp'/(key+'.r6_'+str(child.pid)+'.download.partial'))))
                    peak=0''')
update('receiver_service.py', "                if child.returncode==0 and result['status']=='PASS':completed+=1;success=True;break", '''                if child.returncode==0 and result['status']=='PASS':
                    completed+=1;success=True
                    atomic(folder/'ACTIVE_TRANSFER.json',dict(status='IDLE',completed_files=completed))
                    break
                atomic(folder/'ACTIVE_TRANSFER.json',dict(status='IDLE',completed_files=completed))''')
update('heartbeat.py', '    while psutil.pid_exists(owner_pid):', '    from receiver_progress import progress\n    while psutil.pid_exists(owner_pid):')
update('heartbeat.py', "            code=r'''", "            actual_progress=progress(folder,target)\n            code=r'''")
update('heartbeat.py', 'when_unix=time.time(),shutdown_authorized=False)', 'when_unix=time.time(),shutdown_authorized=False,archive_progress=__PROGRESS__)')
update('heartbeat.py', ".replace('__LOCAL__',repr(target['local_archive']))", ".replace('__LOCAL__',repr(target['local_archive'])).replace('__PROGRESS__',repr(actual_progress))")
for name in ['heartbeat.py', 'receiver_progress.py', 'receiver_service.py', 'archive_worker.py']:
    ast.parse((BASE / name).read_text())
print('Receiver progress update complete; no processes or model started')
