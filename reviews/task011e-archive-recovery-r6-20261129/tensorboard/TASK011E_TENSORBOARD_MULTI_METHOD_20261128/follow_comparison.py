"""Read small completed results, score on local CPU, update native TensorBoard."""
import argparse,base64,csv,hashlib,json,os,pathlib,subprocess,sys,time
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from tensorboard.compat.proto.event_pb2 import Event
from tensorboard.compat.proto.summary_pb2 import Summary
from tensorboard.summary.writer.event_file_writer import EventFileWriter
from tensorboard.util.tensor_util import make_tensor_proto
from tensorboard.plugins.custom_scalar import layout_pb2,metadata

BASE=pathlib.Path(__file__).resolve().parent
ARMS=['A0','A1','A4','A5','A7']
LABELS={'A0':'A0_Original_DROIDW','A1':'A1_D1_endpoint_control','A4':'A4_Rank','A5':'A5_MaxFusion','A7':'A7_UniformFrame'}
OVERVIEW={'ATE_Sim3_RMSE':'ate_sim3_rmse','ATE_Sim3_path_percent':'ate_sim3_path_pct',
    'RPE_t_offset1':'rpe_t_sim3_offset_1','RPE_r_deg_offset1':'rpe_r_deg_offset_1',
    'RPE_t_offset15':'rpe_t_sim3_offset_15','RPE_r_deg_offset15':'rpe_r_deg_offset_15'}

def atomic(path,value):
    tmp=path.with_name(path.name+'.'+str(os.getpid())+'.tmp');tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');os.replace(tmp,path)

def transient_read_error(error):
    return isinstance(error,subprocess.TimeoutExpired) or (
        isinstance(error,RuntimeError) and str(error).startswith('SSH operation exit 255:'))

def fetch(config,known):
    sys.path.insert(0,str(BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))
    from transport import remote
    code='''import pathlib,csv,json,hashlib,base64,time
root=pathlib.Path(TASK);known=set(KNOWN);jobs=[];count=0;failures=[]
for job in csv.DictReader((root/'configs/EXECUTION_ORDER.csv').open()):
 if job['job_key'] in known:continue
 ledger=root/'execution_ledger'/job['job_key'];terminal=ledger/'TERMINAL.json'
 if not terminal.is_file():continue
 raw_terminal=terminal.read_bytes();t=json.loads(raw_terminal)
 if t['status']!='COMPLETE':
  failures.append(dict(job_key=job['job_key'],arm=job['arm'],status=t['status']));continue
 run=root/'runs'/job['seed']/job['window']/job['arm'];path=run/'trajectory.npz'
 c=json.loads((run/'COMPLETE.json').read_text())
 if c['status']!='COMPLETE' or c['frames']!=64 or c['window']!=job['window'] or c['arm']!=job['arm']:raise ValueError('Completed identity mismatch')
 st=path.stat()
 if st.st_size>32*1024:raise ValueError('Unexpectedly large final trajectory')
 if count+st.st_size>256*1024 or len(jobs)>=64:break
 data=path.read_bytes();digest=hashlib.sha256(data).hexdigest()
 a=[x for x in t['artifacts'] if x['path'].endswith('/trajectory.npz')]
 if len(a)!=1 or a[0]['sha256']!=digest or a[0]['bytes']!=len(data) or c['trajectory_sha256']!=digest:raise ValueError('Trajectory/terminal SHA mismatch')
 attempt=json.loads((ledger/'ATTEMPT.json').read_text())
 if attempt['job_key']!=job['job_key']:raise ValueError('Attempt key mismatch')
 jobs.append(dict(job,source_attempt_id=attempt.get('attempt_id'),finished_unix=t['finished_unix'],
   terminal_sha256=hashlib.sha256(raw_terminal).hexdigest(),trajectory_sha256=digest,bytes=len(data),data_b64=base64.b64encode(data).decode()))
 count+=len(data)
print(json.dumps(dict(jobs=jobs,failures=failures,when_unix=time.time(),trajectory_bytes=count,remote_writes=0,GPU_calls=0)))
'''.replace('pathlib.Path(TASK)','pathlib.Path('+repr(config['remote_task'])+')').replace('set(KNOWN)','set('+repr(list(known))+')')
    payload=json.loads(remote(code,timeout=35));cache=BASE/'trajectories';cache.mkdir(exist_ok=True);new=[]
    for job in payload['jobs']:
        expected=config['jobs'].get(job['job_key'])
        if not expected or any(str(job[k])!=str(expected[k]) for k in ['seed','window','arm','order']):raise ValueError('Unexpected job identity')
        data=base64.b64decode(job.pop('data_b64'),validate=True)
        if len(data)!=job['bytes'] or hashlib.sha256(data).hexdigest()!=job['trajectory_sha256']:raise ValueError('Transfer SHA mismatch')
        path=cache/(job['job_key']+'.npz')
        if path.exists():
            if path.read_bytes()!=data:raise ValueError('Preserve different existing local trajectory')
        else:
            with path.open('xb') as out:out.write(data)
        job['trajectory_path']=str(path);atomic(cache/(job['job_key']+'.receipt.json'),job);new.append(job)
    atomic(BASE/'LAST_TRANSFER.json',dict(when_unix=payload['when_unix'],files=len(new),failures=payload['failures'],trajectory_bytes=payload['trajectory_bytes'],remote_writes=0,only_completed_small_files=True))
    return new

def add_layout(writer,config):
    layout=layout_pb2.Layout(version=0)
    category=layout.category.add(title='01 - 五方法公平配对总览 / Five-method matched overview',closed=False)
    for metric in OVERVIEW:
        chart=category.chart.add(title=metric+' — 同一批完整配对窗口均值 / Same matched groups')
        chart.multiline.tag.extend(['matched/'+metric+'/'+LABELS[a] for a in ARMS])
    for seed in ['43','44','45']:
        for window in config['windows']:
            category=layout.category.add(title='Final64 s'+seed+' '+window,closed=True)
            for metric in ['ATE_prefix_fixed_global_Sim3','position_error_fixed_global_Sim3','RPE_t_offset_1','RPE_r_deg_offset_1','RPE_t_offset_15','RPE_r_deg_offset_15']:
                chart=category.chart.add(title=metric+' — 最终轨迹，横轴原RGB帧号 / Final trajectory vs RGB ID')
                chart.multiline.tag.extend(['final/s'+seed+'/'+window+'/'+metric+'/'+LABELS[a] for a in ARMS])
    value=Summary.Value(tag=metadata.CONFIG_SUMMARY_TAG,metadata=metadata.create_summary_metadata(),tensor=make_tensor_proto(layout.SerializeToString(),dtype=7))
    writer.add_event(Event(wall_time=time.time(),step=0,summary=Summary(value=[value])));writer.flush()

def scalar(writer,tag,value,step):
    if value is None or not np.isfinite(value):return
    writer.add_event(Event(wall_time=time.time(),step=int(step),summary=Summary(value=[Summary.Value(tag=tag,simple_value=float(value))])))

def write_run(writer,result):
    if result['status']!='SCORED_FINAL64':return
    prefix='final/s'+str(result['seed'])+'/'+result['window']+'/'
    for metric,points in result['curves'].items():
        for rgb,value in points:scalar(writer,prefix+metric+'/'+LABELS[result['arm']],value,rgb)

def paired_summary(results):
    groups={}
    for result in results:
        if result['status']=='SCORED_FINAL64':groups.setdefault(str(result['seed'])+'/'+result['window'],{})[result['arm']]=result
    matched={key:arms for key,arms in groups.items() if set(arms)==set(ARMS)}
    summary=dict(matched_group_count=len(matched),group_keys=sorted(matched),arms={},descriptive_only=True,selection_or_scheduling_feedback=False)
    if matched:
        for arm in ARMS:
            summary['arms'][arm]={metric:float(np.mean([x[arm]['metrics'][field] for x in matched.values()])) for metric,field in OVERVIEW.items()}
    return summary

def main(once=False):
    config=json.loads((BASE/'CONFIG.json').read_text());sp=BASE/'STATE.json'
    state=json.loads(sp.read_text()) if sp.exists() else dict(written=[],matched_groups=[],warnings=[])
    writer=EventFileWriter(str(pathlib.Path(config['logdir'])/'MULTI_METHOD_FINAL_COMPARISON_R5'),flush_secs=5)
    add_layout(writer,config)
    while not (BASE/'STOP_LOCAL_COMPARISON').exists():
        try:
            known={p.stem for p in (BASE/'scores').glob('*.json')} if (BASE/'scores').exists() else set()
            try:jobs=fetch(config,known)
            except Exception as error:
                if not transient_read_error(error):raise
                state.update(network_warning=dict(when_unix=time.time(),type=type(error).__name__,message=str(error)[:160]),
                    experiment_signalled=False)
                atomic(sp,state);writer.flush()
                if once:raise
                time.sleep(120);continue
            state.pop('network_warning',None)
            if jobs:
                batch=BASE/('BATCH_'+str(time.time_ns())+'.json');atomic(batch,jobs)
                proc=subprocess.run([config['cpu_python'],'-B',str(BASE/'comparison_math.py'),'--batch',str(batch)],cwd=BASE,
                    capture_output=True,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                (BASE/('SCORER_'+str(time.time_ns())+'.log')).write_bytes(proc.stdout+proc.stderr)
                if proc.returncode:raise RuntimeError('CPU scorer failed; only this visualizer stops')
            results=[json.loads(p.read_text()) for p in sorted((BASE/'scores').glob('*.json'))]
            written=set(state['written'])
            for result in results:
                if result['job_key'] not in written:write_run(writer,result);written.add(result['job_key'])
            summary=paired_summary(results)
            if summary['group_keys']!=state['matched_groups'] and summary['matched_group_count']:
                for arm,values in summary['arms'].items():
                    for metric,value in values.items():scalar(writer,'matched/'+metric+'/'+LABELS[arm],value,summary['matched_group_count'])
                scalar(writer,'coverage/five_arm_matched_groups',summary['matched_group_count'],summary['matched_group_count'])
            state.update(written=sorted(written),matched_groups=summary['group_keys'],updated_unix=time.time(),pid=os.getpid(),
                evaluated_runs=len(results),complete_paired_groups=summary['matched_group_count'],remote_writes=0,models_imported=0,GPU_calls=0)
            transfer=json.loads((BASE/'LAST_TRANSFER.json').read_text());state['failed_terminals']=transfer['failures']
            for arm in ARMS:
                scalar(writer,'coverage/completed_final64/'+LABELS[arm],sum(r['arm']==arm for r in results),len(results))
                scalar(writer,'coverage/failed_terminals/'+LABELS[arm],sum(r['arm']==arm for r in transfer['failures']),len(results))
            atomic(BASE/'PAIRED_SUMMARY.json',summary);atomic(sp,state)
            writer.flush()
        except Exception as error:
            state.update(last_error=dict(when_unix=time.time(),type=type(error).__name__,message=str(error)),experiment_signalled=False)
            atomic(sp,state);writer.close();raise
        if once:break
        time.sleep(120)
    writer.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--once',action='store_true');main(p.parse_args().once)
