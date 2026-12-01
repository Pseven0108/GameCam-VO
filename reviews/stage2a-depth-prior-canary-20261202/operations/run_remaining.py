"""Run only the remaining approved Stage2A pairs, stopping on any failure."""
import json
import time
from control import HERE,write
from manage import start,status,upload_input,deliver,cleanup_input

SEQUENCES=['walking_xyz','downtown1','downtown3','bonn_crowd','train_010_00245-00308','train_031_00042-00105','train_034_00956-01019']


def completed():
    result={}
    for folder in (HERE/'received').glob('*'):
        if (folder/'DELIVERY_VERIFIED.json').is_file():
            a=json.loads((folder/'attempt.json').read_text())
            if a['status']=='COMPLETE':result[(a['sequence'],a['arm'])]=folder.name
    return result


def main():
    done=completed();assert all(('train_004_01658-01721',arm) in done for arm in ['M3D_FocalFix','DA3_Direct'])
    for seq in SEQUENCES:
        arms=['DA3_Direct','M3D_FocalFix'] if seq=='walking_xyz' else ['M3D_FocalFix','DA3_Direct']
        if all((seq,arm) in done for arm in arms):continue
        upload_input(seq)
        for arm in arms:
            if (seq,arm) in done:continue
            name=start(seq,arm,'a01');last=None
            while True:
                s=status(name);a=s.get('attempt') or {};state=a.get('status')
                write(HERE/'MATRIX_LIVE_STATUS.json',dict(completed=len(done),total=16,active=name,remote=s,updated=time.time()))
                if state!=last:
                    print('STATE',name,state,'completed',len(done),'/16',flush=True);last=state
                if state=='COMPLETE':
                    deliver(name);done[(seq,arm)]=name
                    print('PROGRESS',len(done),'/16',name,'seconds',round(a['elapsed_seconds'],2),'peakMiB',a['peak_gpu_used_mib'],flush=True)
                    break
                if state in ('FAILED','PREFLIGHT_FAILED','ARTIFACT_VALIDATION_FAILED') or (not s['alive'] and state not in ('COMPLETE',)):
                    print('FAILED',json.dumps(s),flush=True);raise RuntimeError('Stopped matrix on failure '+name)
                time.sleep(8)
        cleanup_input(seq)
    assert len(done)==16
    write(HERE/'MATRIX_COMPLETE.json',dict(status='ALL_16_DELIVERED_VERIFIED',time=time.time(),runs=[dict(sequence=s,arm=a,name=n) for (s,a),n in done.items()],gate_run=False,Stage2B_started=False))
    print('MATRIX_ALL_16_COMPLETE',flush=True)


if __name__=='__main__':main()
