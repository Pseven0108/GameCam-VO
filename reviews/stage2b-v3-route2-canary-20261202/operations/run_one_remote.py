"""One serialized attempt, resource guard, protocol validation, artifact sealing."""
import argparse
import copy
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
import numpy as np
import yaml

HERE=Path(__file__).resolve().parent
DATA=Path('/root/rivermind-data/STAGE2B_V3_ROUTE2_CANARY_20261202')
HIST=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
SCRATCH=Path('/root/STAGE2B_V3_ROUTE2_CANARY_20261202_scratch')
PYTHON='/opt/gamecam-viper-fullseq-3090-20261120-061408/envs/wild/bin/python'
BASE=Path('/root/rivermind-data/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/data')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def sample():
    parts=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True,timeout=10).strip().split(',')
    return dict(used_mib=int(parts[0]),free_mib=int(parts[1]),util_percent=int(parts[2]),root_free=shutil.disk_usage(SCRATCH).free,data_free=shutil.disk_usage(DATA).free)


def rows(path):return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def validate(run,meta):
    # Before the matrix-wide seal inspect telemetry only. Prediction pose
    # arrays and trajectory text are not parsed until post-seal scoring.
    tel=run/'telemetry';scene=run/'outputs'/meta['config']['scene']
    all_b=rows(tel/'BA_CALLS.jsonl')
    b=[x for x in all_b if 'call' in x];phases=sorted(set(x['phase'] for x in b))
    required={'INITIALIZATION_FIRST_STAGE','INITIALIZATION_SECOND_STAGE','FRONTEND_MAIN_LOOP_LOCAL_BA','FINAL_GLOBAL_BA','TRAJECTORY_FILLER'}
    assert required<=set(phases),phases
    assert all(x['alpha_prior']==1 and x['gamma_prior_effective']==x['gamma_prior_base'] for x in b)
    front=[x for x in b if x['phase']=='FRONTEND_MAIN_LOOP_LOCAL_BA']
    assert front and all(x['metric_depth_reg'] and x['enable_udba'] and x['enable_update_uncer'] for x in front)
    final_calls=[x for x in b if x['phase']=='FINAL_GLOBAL_BA']
    assert [x['final_pass'] for x in final_calls]==[1]*7+[2]*12
    free=meta['arm']=='R2v3_M3D_CleanPass1_FreePass2Gauge'
    for x in final_calls:
        p1=x['final_pass']==1
        expected=min(x['gamma_depth_base'],.001) if p1 else (0.0 if free else min(x['gamma_depth_base'],.00008))
        assert x['metric_depth_reg']==(p1 or not free)
        assert abs(x['gamma_depth_effective']-expected)<1e-12
        assert x['enable_udba'] and not x['enable_update_uncer'] and not x['motion_only']
    assert all(x['gamma_depth_effective']==x['gamma_depth_base'] for x in b if x['phase']!='FINAL_GLOBAL_BA')
    k=rows(tel/'INPUT_K.jsonl');assert len(k)==meta['frames']
    d=rows(tel/'DEPTH_PREDICTIONS.jsonl');assert d and all(x['shape']==meta['hw'] for x in d)
    stats=rows(tel/'ROUTE2_FILTER_STATS.jsonl')
    enter=[x for x in stats if x['event']=='FINAL_ENTER'];exit=[x for x in stats if x['event']=='FINAL_EXIT']
    restored=[x for x in stats if x['event']=='FINAL_RESTORED']
    assert len(enter)==len(exit)==len(restored)==1
    assert restored[0]['prior_storage_restored'] and restored[0]['prior_values_restored']
    assert restored[0]['metric_depth_reg'] and restored[0]['gamma_depth']==meta['config']['tracking']['uncertainty_params']['gamma_depth']
    assert all(x['event'] in ('FINAL_ENTER','PASS2_ENTER','FINAL_EXIT','FINAL_RESTORED') for x in stats)
    assert all(x['route2_stats'] is None for x in b if x['phase']!='FINAL_GLOBAL_BA')
    assert all(x['conflict_stats']['status']=='NATIVE_M3D_ONLINE_FINAL_ONLY_V3' for x in b if x['phase']=='FRONTEND_MAIN_LOOP_LOCAL_BA')
    gauge=[x for x in all_b if x.get('event')=='GAUGE_RESTORE']
    assert len(gauge)==int(free)
    receipt=json.loads((tel/'OBSERVER_RECEIPT.json').read_text())
    events=rows(tel/'CAUSAL_EVENTS.jsonl');assert events
    for path in [tel/'causal_emissions.npz',tel/'causal_updates.npz',tel/'pre_final_ba_state.npz',scene/'video.npz',scene/'traj/est_poses_full.txt']:
        assert path.is_file() and path.stat().st_size>0,path
    assert not list(run.rglob('gt_poses.txt'))
    return dict(phases=phases,BA_calls=len(b),online_first_releases=receipt['emitted_poses'],final_keyframes=events[-1]['keyframes'],expected_full_trajectory_rows=meta['frames'],input_frames=len(k),depth_predictions=len(d),no_GT_files=True,first_depth=d[0],trajectory_content_validation='Deferred until all16 input/output seal',filter_calls=19,final_scale_diagnostic=exit[0],online_filter_calls=0,prior_restoration=restored[0])


def main():
    p=argparse.ArgumentParser();p.add_argument('--sequence',required=True)
    p.add_argument('--arm',choices=['R2v3_M3D_CleanPass1_FreePass2Gauge', 'R2v3_M3D_CleanMicroTail'],required=True);p.add_argument('--attempt',default='a01');a=p.parse_args()
    assert sys.executable==PYTHON,(sys.executable,PYTHON)
    meta=next(s for s in json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']==a.sequence)
    meta=copy.deepcopy(meta);meta['arm']=a.arm
    name=f'{a.sequence}__{a.arm}__s43_{a.attempt}';run=SCRATCH/'runs'/name;run.mkdir(parents=True,exist_ok=False)
    (run/'telemetry').mkdir();(run/'outputs').mkdir()
    cfg=copy.deepcopy(meta['config']);cfg.pop('inherit_from',None)
    cfg.update(stride=1,max_frames=-1,setup_seed=43,device='cuda:0',fast_mode=True,debug=False,gui=False,droidvis=False,save_gt_poses=False)
    cfg['data']['input_folder']=str(SCRATCH/'inputs'/a.sequence);cfg['data']['output']=str(run/'outputs')
    cfg['mono_prior'].update(save_depth=False,save_feature=False)
    cfg['mapping'].update(enable=False,online_plotting=False,eval_before_final_ba=False)
    cfg['tracking']['uncertainty_params']['visualize']=False
    cfg['tracking']['pretrained']=str(BASE/'droid.pth')
    assert cfg['tracking']['frontend']['enable_opt_dyn_mask'] is True
    assert cfg['tracking']['uncertainty_params']['activate'] is True
    assert cfg['tracking']['backend']['metric_depth_reg'] is True
    assert cfg['tracking']['backend']['final_ba'] is True
    assert cfg['tracking']['frontend']['enable_online_ba'] is False
    assert cfg['mapping']['full_resolution'] is False
    assert cfg['traj_filler']['use_dino_features'] is False
    config=run/'config.yaml';config.write_text(yaml.safe_dump(cfg,sort_keys=False))
    env=os.environ.copy();env.update(CUDA_VISIBLE_DEVICES='0',TORCH_HOME=str(HIST/'torch_cache'),GAMECAM_METRIC3D_REPO=str(HIST/'baselines/droid_w/prior_sources/Metric3D'),GAMECAM_FIT3D_REPO=str(HIST/'baselines/droid_w/prior_sources/FiT3D'),GAMECAM_SINGLE_PROCESS_TRACKING='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONHASHSEED='43',PYTHONUNBUFFERED='1',OMP_NUM_THREADS='4',MPLBACKEND='Agg',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(SCRATCH/'tmp'))
    env['PYTHONPATH']='/root/STAGE2A_BA_PRIOR_CANARY_20261202_scratch/assets/deps'+':'+str(HERE)
    command=[PYTHON,str(HERE/'launch.py'),'--sequence',a.sequence,'--arm',a.arm,'--config',str(config),'--telemetry',str(run/'telemetry')]
    record=dict(name=name,sequence=a.sequence,arm=a.arm,seed=43,status='PREFLIGHT',config_sha256=sha(config),runtime_sha256={p.name:sha(p) for p in HERE.glob('*.py')},command=command,start=time.time(),GT_pose_read=False)
    def receipt(): (run/'attempt.json').write_text(json.dumps(record,indent=2,allow_nan=False))
    receipt();other=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'],text=True).strip()
    assert not other,other
    before=sample()
    if not (before['root_free']>2.7*1024**3 and before['data_free']>10*1024**3):
        record.update(status='PREFLIGHT_FAILED',resources_before=before);receipt()
        raise RuntimeError('Disk admission failed '+str(before))
    record.update(status='RUNNING',resources_before=before);receipt()
    peak=0;minroot=before['root_free'];started=time.monotonic()
    with (run/'stdout.log').open('w',buffering=1) as log,(run/'resources.jsonl').open('w',buffering=1) as res:
        proc=subprocess.Popen(command,env=env,cwd=HIST/'source',stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        record['pid']=proc.pid;receipt()
        try:
            while proc.poll() is None:
                s=sample();s['elapsed_s']=time.monotonic()-started;res.write(json.dumps(s)+'\n')
                peak=max(peak,s['used_mib']);minroot=min(minroot,s['root_free'])
                if s['root_free']<2*1024**3 or s['data_free']<10*1024**3:raise RuntimeError('Disk safety floor reached')
                time.sleep(2)
            code=proc.wait()
        except BaseException as exc:
            record['monitor_error']=repr(exc)
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=30)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            code=proc.returncode or 1
    record.update(exit_code=code,elapsed_seconds=time.monotonic()-started,peak_gpu_used_mib=peak,min_root_free_bytes=minroot,resources_after=sample(),end=time.time(),status='FAILED' if code else 'VALIDATING')
    receipt()
    if code==0:
        try:record['validation']=validate(run,meta);record['status']='COMPLETE'
        except Exception as exc:record['validation_error']=repr(exc);record['status']='ARTIFACT_VALIDATION_FAILED';code=1
    receipt()
    sealed={str(p.relative_to(run)):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in run.rglob('*') if p.is_file()}
    (run/'SEALED_SHA256.json').write_text(json.dumps(sealed,indent=2))
    (DATA/f'{name}.status.json').write_text(json.dumps(record,indent=2))
    print(json.dumps(record,indent=2),flush=True)
    return code


if __name__=='__main__':raise SystemExit(main())
