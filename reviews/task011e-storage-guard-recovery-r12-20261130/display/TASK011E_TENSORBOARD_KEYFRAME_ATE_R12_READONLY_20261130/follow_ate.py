"""Low-frequency local-only ATE sidecar. Does not signal or modify the experiment."""
import argparse,hashlib,json,os,pathlib,sys,time
os.environ['CUDA_VISIBLE_DEVICES']='-1'
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pose_ate import BASE,extract,evaluate,frozen_alignment

def atomic(path,value):
    temp=path.with_name(path.name+'.'+str(os.getpid())+'.tmp')
    temp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8');os.replace(temp,path)

def main(once=False):
    from tensorboard.compat.proto.event_pb2 import Event
    from tensorboard.compat.proto.summary_pb2 import Summary
    from tensorboard.summary.writer.event_file_writer import EventFileWriter
    cfg=json.loads((BASE/'CONFIG.json').read_text());statepath=BASE/'STATE.json'
    state=json.loads(statepath.read_text()) if statepath.exists() else dict(groups={},errors=[],written=0)
    fit=frozen_alignment(cfg['frozen_scorer'],cfg['frozen_scorer_sha256'])
    writers={}
    while not (BASE/'STOP_LOCAL_ATE').exists():
        try:
            groups={}
            for path in pathlib.Path(cfg['archive_root'],'manifests').glob('*.archive.json'):
                value=json.loads(path.read_text(encoding='utf-8'));logical=value['logical_path'].split('/')
                if value.get('kind')!='compressed_snapshot' or len(logical)!=6 or logical[:3]!=['fixed_state','snapshots',cfg['attempt_id']]:continue
                seed,window,filename=logical[3:]
                # Strictly scope to this original attempt, known windows and sealed A0 files.
                if window not in cfg['windows'] or not filename.endswith('.pt.gcz'):continue
                call=int(filename.removeprefix('local_ba_').removesuffix('.pt.gcz'))
                groups.setdefault(seed+'/'+window,[]).append((call,path))
            for key,items in sorted(groups.items()):
                items.sort();previous=state['groups'].get(key,-1)
                if previous<0:
                    selected=[items[i] for i in sorted(set([0,len(items)//2,len(items)-1]))]
                else:selected=[items[-1]] if items[-1][0]>previous else []
                for call,path in selected:
                    record,poses,usage,info=extract(path)
                    seed,window=key.split('/')
                    expected=cfg['attempt_id']+'_s'+seed+'_'+window+'_A0'
                    if record['attempt_id']!=expected or record['call']!=call or record['sequence']!=cfg['windows'][window]['sequence']:
                        raise ValueError('Snapshot identity differs from archive path')
                    result=evaluate(record,poses,cfg['windows'][window],fit)
                    result.update(usage,observed_unix=time.time(),archive_manifest=str(path),snapshot_sha256=info['sha256'])
                    run='online_ATE_A0_BA_sources_R12/s'+key
                    if key not in writers:writers[key]=EventFileWriter(str(pathlib.Path(cfg['logdir'])/run),flush_secs=5)
                    values={'ATE_subset/Sim3_RMSE_VIPER_units':result['sim3_ate_rmse'],
                        'ATE_subset/SE3_RMSE_VIPER_units':result['se3_ate_rmse'],
                        'alignment/scale_est_to_GT':result['scale_est_to_gt'],'alignment/rank':result['alignment_rank'],
                        'coverage/source_keyframes':result['keyframes'],'coverage/latest_RGB':result['last_rgb'],
                        'reader/seconds':usage['seconds'],'reader/compressed_KiB':usage['compressed_bytes_read']/1024}
                    for tag,value in values.items():
                        writers[key].add_event(Event(wall_time=result['observed_unix'],step=call,
                            summary=Summary(value=[Summary.Value(tag=tag,simple_value=float(value))])))
                    writers[key].flush()
                    with (BASE/'ATE_OBSERVATIONS.jsonl').open('a',encoding='utf-8') as out:out.write(json.dumps(result,allow_nan=False)+'\n')
                    state['groups'][key]=call;state['written']+=1
            state.update(updated_unix=time.time(),pid=os.getpid(),remote_writes=0,remote_connections=0,
                GPU_calls=0,Torch_imported='torch' in sys.modules,metric_scope='A0_PRE_BA_SOURCE_KEYFRAME_SUBSET_ONLY')
            atomic(statepath,state)
        except Exception as error:
            state['errors'].append(dict(when_unix=time.time(),type=type(error).__name__,message=str(error)))
            atomic(statepath,state)
            # Visualization failure never signals or changes any research process.
            raise
        if once:break
        time.sleep(60)
    for writer in writers.values():writer.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--once',action='store_true');a=p.parse_args();main(a.once)
