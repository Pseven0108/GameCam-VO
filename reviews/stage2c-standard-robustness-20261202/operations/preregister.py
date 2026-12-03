"""Preregister the exact user gates and byte-verify historical references."""
import json
import time
from control import HERE,write
from prepare_inputs import sha
from protocol import *

def main():
    assert not (HERE/'PREREGISTRATION.json').exists()
    refs=[];missing=[]
    for seq in CANARY:
        for arm in ARMS:
            parent=HERE.parent/('STAGE2A_BA_PRIOR_CANARY_20261202' if arm==PARENT else 'STAGE2B_V4_ROUTE2_CANARY_20261202')
            folders=[f for f in (parent/'received').glob(f'{seq}__{arm}__s43_*') if (f/'DELIVERY_VERIFIED.json').exists()]
            try:
                assert len(folders)==1,(seq,arm,len(folders))
                folder=folders[0];a=json.loads((folder/'attempt.json').read_text())
                assert a['status']=='COMPLETE' and a['seed']==43 and a['arm']==arm and a['sequence']==seq
                sealed=json.loads((folder/'SEALED_SHA256.json').read_text())
                for rel,row in sealed.items():
                    p=folder/rel;assert p.is_file() and p.stat().st_size==row['bytes'] and sha(p)==row['sha256'],str(p)
                files={p.relative_to(folder).as_posix():dict(bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(folder.rglob('*')) if p.is_file()}
                refs.append(dict(sequence=seq,arm=arm,seed=43,name=folder.name,directory=str(folder),files=files,
                    source_seal_sha256=sha(folder/'SEALED_SHA256.json'),verified_files=len(sealed),status='HASH_VERIFIED'))
                print('REFERENCE_VERIFIED',seq,arm,len(files),'files',flush=True)
            except (AssertionError,FileNotFoundError,KeyError) as e:
                missing.append(dict(sequence=seq,arm=arm,seed=43,reason=str(e)))
    write(HERE/'HISTORICAL_REFERENCES.json',dict(status='VERIFIED_REFERENCES_FROZEN',runs=refs,reruns_required=missing,
        files_verified=sum(len(x['files']) for x in refs),GT_pose_read=False,predicted_trajectory_content_read=False,time=time.time()))
    prereg=dict(status='FROZEN_PRE_GPU',stage='Stage2C_Standard_Robustness',seeds=list(SEEDS),
        arms=list(ARMS),scientific_parent=PARENT,candidate=CANDIDATE,sequences=list(SEQUENCES),
        canary=list(CANARY),out_of_sample_real=list(NEW),total_runs=96,matched_pairs=48,
        reused_runs=len(refs),new_runs=96-len(refs),retired_arms_not_run=['DA3_Direct','R2v4_M3D_WarmP1_DualFreeGauge'],
        frozen_algorithm=dict(pass1_steps=7,pass2_calls=[12],pass1_gamma_max=.005,pass2_gamma=0.,
            pass1_metric_depth_reg=True,pass2_metric_depth_reg=False,agree_log_thresh=1.25,gauge_clamp=[.05,20.]),
        configuration=dict(buffer_long900=list(LONG),buffer_other_real=560,buffer_viper=96,
            gamma_downtown_and_viper=.01,gamma_TUM_Bonn=.001,setup_seed_parameterized=True,
            PYTHONHASHSEED_parameterized=True,GAMECAM_SINGLE_PROCESS_TRACKING='1'),
        supports=['OWN_OUTPUT_SUPPORT','PAIRWISE_INTERSECTION'],
        stages=['online_keyframes','final_keyframes','final_full'],retain_all_RPE=True,
        statistics=['mean','std','median','worst','min','max','paired_change','win_rate'],
        layers=dict(A_Canary=dict(sequences=list(CANARY),pairs=24),B_OOD_Real=dict(sequences=list(NEW),pairs=24),
            C_All=dict(sequences=list(SEQUENCES),pairs=48)),
        units=dict(real='m',viper='game units',cross_unit_mean_prohibited=True),
        gate_support='PAIRWISE_INTERSECTION',gate_stage='final_full',
        gates=dict(real=dict(pairs=36,complete=True,frame_coverage=1.,hardware_and_dispatch_audit=True,
            SE3_mean_parent_ratio_max=1.,SE3_pair_parent_ratio_max=1.05,
            absolute_caps_mean_and_worst=dict(bonn_crowd=.024,walking_xyz=.024,downtown1=.45,downtown3=.32),
            Sim3_mean_parent_ratio_max=1.05,Sim3_pair_parent_ratio_max=1.10),
            viper=dict(anchor_sequences=['train_010_00245-00308','train_034_00956-01019'],anchor_runs=6,
                final_pre_disp_ratio_range=[.85,1.15],
                SE3_mean_and_pair_parent_ratio_max=1.05,
                SE3_nonregression_sequences=['train_004_01658-01721','train_031_00042-00105','train_034_00956-01019'],
                night_separate_fields=['SE3','Sim3','alignment_scale','raw_path_ratio'],night_geometry_unresolved=True)),
        GT_files=dict(downtown1='traj_gt_fastlivo.txt',downtown2='traj_gt_fastlivo.txt',
            **{s:'traj_gt.txt' for s in ['downtown3','downtown4','downtown5','downtown6','downtown7']}),
        disk_policy=dict(local_start_min_free_bytes=LOCAL_MIN_FREE,root_runtime_floor_bytes=ROOT_MIN_FREE,
            data_runtime_floor_bytes=DATA_MIN_FREE,all_input_packages_frozen_remote_before_GPU=True,
            one_run_then_deliver_hash_verify_then_remove_entire_owned_remote_run=True),
        power_policy='KEEP_REMOTE_ONLINE',GT_pose_read=False,scoring_source_read=False,
        no_GT_or_scorer_source_before_all96_seal=True,
        core_manifest_sha256=sha(HERE/'FROZEN_V4_CORE.json'),task_spec_sha256=sha(HERE/'TASK_SPEC.md'),
        code_seal_required_before_GPU=True,new_stage_beyond_C_authorized=False,time=time.time())
    write(HERE/'PREREGISTRATION.json',prereg)
    print('PREREGISTERED',len(refs),'reused',96-len(refs),'new',flush=True)

if __name__=='__main__':main()
