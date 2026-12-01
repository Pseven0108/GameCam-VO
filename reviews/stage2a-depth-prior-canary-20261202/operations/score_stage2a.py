"""Independent CPU scoring after all 16 outputs are sealed and delivered."""
import csv
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from control import HERE,write

STAGE1=HERE.parent/'STAGE1_RULER_CONFLICT_BENCH_20261201'
CLEAN=HERE.parent/'CLEAN_LATEST_REALWORLD_E1_20261201'
R3=Path(r'D:\aaa\GameCam-VO-ONLINE-LOCAL-SCALE-20261130-R3')
ARMS=['Native','M3D_FocalFix','DA3_Direct','E1']


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def csvwrite(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)


def load(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def quaternion_poses(rows):
    p=np.repeat(np.eye(4)[None],len(rows),axis=0);p[:,:3,3]=rows[:,1:4];p[:,:3,:3]=Rotation.from_quat(rows[:,4:8]).as_matrix();return p


def verify_and_collect():
    meta=json.loads((HERE/'INPUTS_FROZEN.json').read_text());runs={};files=[]
    for folder in (HERE/'received').glob('*'):
        if not (folder/'attempt.json').is_file():continue
        attempt=json.loads((folder/'attempt.json').read_text())
        if attempt['status']!='COMPLETE':continue
        assert (folder/'DELIVERY_VERIFIED.json').is_file()
        seal=json.loads((folder/'SEALED_SHA256.json').read_text())
        for rel,r in seal.items():
            p=folder/rel;assert p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],p
            files.append(dict(path=str(p.relative_to(HERE)),**r))
        key=(attempt['sequence'],attempt['arm']);assert key not in runs,key
        runs[key]=(folder,attempt)
    expected={(s['sequence'],arm) for s in meta['sequences'] for arm in ['M3D_FocalFix','DA3_Direct']}
    assert set(runs)==expected,(set(runs),expected)
    oldseal=json.loads((STAGE1/'PRE_GT_SEAL.json').read_text())
    stage1files={x['path']:x for x in oldseal['files']}
    old=json.loads((STAGE1/'INPUTS_FROZEN.json').read_text());predictions={};attempts={}
    for (seq,arm),(folder,a) in runs.items():
        tel=folder/'telemetry';scene=folder/'outputs'/next(s for s in meta['sequences'] if s['sequence']==seq)['config']['scene']
        first=load(tel/'causal_emissions.npz');video=load(scene/'video.npz');full=np.loadtxt(scene/'traj/est_poses_full.txt',ndmin=2)
        assert np.all(first['timestamps']<=first['emitted_at'])
        for stage,ts,poses in [('online_keyframes',first['timestamps'],first['c2w']),('final_keyframes',video['timestamps'],video['poses']),('final_full',full[:,0],quaternion_poses(full))]:
            predictions[(seq,arm,stage)]=(ts.astype(int),poses.astype(float));attempts[(seq,arm)]=a
    for m in old['maps']:
        arm='Native' if m['arm'] in ('native','D1') else 'E1'
        for stage,suffix in [('online_keyframes','online'),('final_keyframes','keyframes'),('final_full','final')]:
            p=STAGE1/'observations'/m['id']/f'RAW_{suffix}.npz'
            if not p.exists():continue
            rel=p.relative_to(STAGE1).as_posix();r=stage1files[rel]
            assert sha(p)==r['sha256'] and p.stat().st_size==r['bytes']
            z=load(p);predictions[(m['sequence'],arm,stage)]=(z['timestamps'].astype(int),z['c2w'].astype(float))
            files.append(dict(path=str(p),source='Stage1 sealed historical raw trajectory',**{k:v for k,v in r.items() if k!='path'}))
    seal=dict(status='SEALED_PRE_GT',time=time.time(),GT_pose_read=False,runs=16,files=files,paused_arm='DA3_ConflictGate',input_manifest_sha256=sha(HERE/'INPUTS_FROZEN.json'))
    write(HERE/'scoring/PRE_GT_SEAL.json',seal)
    return meta,predictions,attempts


def main():
    meta,predictions,attempts=verify_and_collect()
    # These imports don't read GT. The reference loader is first called below.
    sys.path.insert(0,str(CLEAN));sys.path.insert(0,str(HERE.parent.parent))
    from score_part2 import reference,metric
    from evaluate_canary import raw_rpe
    veval=module('stage2a_viper_evaluation',Path(r'D:\aaa\GameCam-VO-DEPTH-CROSS-WINDOW-20261129\candidate\src\evaluation.py'))
    viper_meta={w['window']:w for w in json.loads((R3/'PROTOCOL.json').read_text())['windows']}
    refs={};gtfiles=[];rows=[];aligned={};domain={s['sequence']:s['domain'] for s in meta['sequences']}
    def score(seq,arm,stage,ts,poses,support):
        if domain[seq]=='real':
            r,detail=metric(seq,arm,stage,ts,poses,refs[seq]);r.update(se3_ate_rmse=r['se3_ate_rmse_m'],sim3_ate_rmse=r['sim3_ate_rmse_m'],unit='m',path_ratio=r['raw_path_ratio'])
        else:
            gt=refs[seq]['gt_c2w'][ts].astype(float);ids=refs[seq]['rgb_ids'][ts]
            r,detail=veval.evaluate(poses,gt,ids)
            r.update(se3_ate_rmse=r['ate_se3_rmse'],sim3_ate_rmse=r['ate_sim3_rmse'],alignment_scale=r['global_sim3_scale'],path_ratio=r['raw_path_ratio'],unit='game_units',gt_matched_pose_count=len(ts),predicted_pose_rows=len(ts))
            lookup={int(t):i for i,t in enumerate(ts)}
            for lag in (1,15):
                pairs=[(j,lookup[int(t)+lag]) for j,t in enumerate(ts) if int(t)+lag in lookup]
                vals=raw_rpe(gt,poses,pairs)
                for k,v in vals.items():r[f'raw_rpe{lag}_input_rgb_'+k.replace('_m','_game_units')]=v
        r.update(sequence=seq,method=arm,stage=stage,support=support,domain=domain[seq],input_frames=next(s['frames'] for s in meta['sequences'] if s['sequence']==seq))
        r['pose_coverage']=len(ts)/r['input_frames']
        if (seq,arm) in attempts:
            a=attempts[(seq,arm)];r.update(runtime_seconds=a['elapsed_seconds'],wall_fps=r['input_frames']/a['elapsed_seconds'],peak_gpu_used_mib=a['peak_gpu_used_mib'],final_keyframe_count=a['validation']['final_keyframes'],online_first_release_count=a['validation']['online_first_releases'])
        return r,detail
    for s in meta['sequences']:
        seq=s['sequence']
        if s['domain']=='real':
            refs[seq]=reference(seq);gtfiles.append(dict(sequence=seq,path=refs[seq]['gt_file'],sha256=refs[seq]['raw_gt_sha256']))
        else:
            p=Path(viper_meta[seq]['data'])/'offline_gt.npz';refs[seq]=load(p);gtfiles.append(dict(sequence=seq,path=str(p),sha256=sha(p)))
        for (q,arm,stage),(ts,poses) in predictions.items():
            if q!=seq:continue
            assert len(ts)==len(poses) and np.all(np.diff(ts)>0) and np.isfinite(poses).all()
            r,d=score(seq,arm,stage,ts,poses,'OWN_OUTPUT_SUPPORT');rows.append(r);aligned['|'.join((seq,arm,stage))]=d
        print('SCORED',seq,flush=True)
    common=[]
    for s in meta['sequences']:
        seq=s['sequence']
        for stage in ['online_keyframes','final_keyframes','final_full']:
            arms=[arm for arm in ARMS if (seq,arm,stage) in predictions]
            shared=sorted(set.intersection(*[set(predictions[(seq,arm,stage)][0]) for arm in arms]))
            if len(shared)<3:continue
            for arm in arms:
                ts,poses=predictions[(seq,arm,stage)];idx={int(t):i for i,t in enumerate(ts)};p=poses[[idx[t] for t in shared]]
                r,_=score(seq,arm,stage,np.array(shared),p,'INTERSECTION_OF_ALL_AVAILABLE_METHODS');r['common_methods']='|'.join(arms);common.append(r)
    csvwrite(HERE/'scoring/ALL_TRAJECTORY_METRICS.csv',rows);csvwrite(HERE/'scoring/COMMON_SUPPORT_METRICS.csv',common)
    # Alignment details can include NumPy arrays; convert recursively.
    def plain(v):
        if isinstance(v,np.ndarray):return v.tolist()
        if isinstance(v,np.generic):return v.item()
        if isinstance(v,dict):return {k:plain(x) for k,x in v.items()}
        if isinstance(v,(list,tuple)):return [plain(x) for x in v]
        return v
    write(HERE/'scoring/ALIGNMENT_DETAILS.json',plain(aligned))
    write(HERE/'scoring/SCORING_COMPLETE.json',dict(status='COMPLETE',time=time.time(),runs=16,own_support_trajectories=len(rows),common_support_trajectories=len(common),ground_truth_files=gtfiles,formal_metric_scoring_after_complete_prediction_seal=True,preseal_GT_array_schema_inspection='See GT_ACCESS_DEVIATION.json; no values interpreted or fed back to runs',seal_sha256=sha(HERE/'scoring/PRE_GT_SEAL.json'),gate_experiment=False,Stage2B_started=False))
    print('SCORED_ALL',len(rows),len(common),flush=True)


if __name__=='__main__':main()
