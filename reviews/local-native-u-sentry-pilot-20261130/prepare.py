"""Resolve and freeze authorized protocol and protected assets before GPU work."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import pathlib,subprocess,numpy as np
from sentry_utils import *
assert not (ROOT/'PROTOCOL.json').exists(),'Preparation already completed'
old=read(path('D:/aaa/GameCam-VO-U-ANYUP-PILOT-20261130/PROTOCOL.json'))
p={k:old[k] for k in ['windows','seeds','frames','tracking_hw','stride','buffer','gamma_depth','A5','units','aggregation']}
p.update(study='NATIVE_U_TRUSTED_OBJECT_HISTORY_SENTRY_STYLE',date='2026-11-30',authorization='User approved preceding four-arm proposal; local CPU and RTX5060 only',
    arms=['BASE_U','PLAIN_HISTORY_U','TRUSTED_HISTORY_U','UNIFORM_U'],max_tracking_runs=48,
    scope='Only frontend main-loop local BA geometric observation weights; native U model/gradient/updates and final BA/filler retained',
    sam=dict(repository='https://github.com/HamadYA/SENTRY',commit='dd4486c7eeadd7e7022854e29e95e3101390ce65',model='sam21-T',
      checkpoint='weights/sam2.1_hiera_tiny.pt',precision='FP32',autocast=False,batch=1,model_image_size=1024,
      initialization='RGB first frame only, automatic masks; no GT boxes or manual object choice',
      amg=dict(points_per_side=16,points_per_batch=1,pred_iou_thresh=.8,stability_score_thresh=.95,crop_n_layers=0,output_mode='binary_mask'),
      max_objects=4,min_initial_area_fraction=.005,max_initial_area_fraction=.30,initial_mask_nms_iou=.5,
      selection='Descending predicted_iou * stability_score, then area, then original proposal index; greedy mask IoU NMS',
      sentry_config='configs/sentry/default.yaml',causal='Forward SENTRY processing with reverse checks using only current and previous RGB; no final-video path selection',
      adaptation='Official SENTRY-S2 outputs and official reverse score thresholds; extra explicit U-history eligibility gate on chosen mask, not inferred from absence of rescue'),
    history=dict(length=3,min_entries=3,blend=.25,max_absolute_weight_change=.1,erosion_fullres_pixels=1,min_ba_cells=8,
      overlap_conflict_iou=.5,weight_jump_reset=.2,max_age_rgb_frames=8,
      summary='Median raw native UBA factor over mask interior, one record per surviving newly committed keyframe; never save filtered factors',
      apply='Current raw source UBA factor blended toward median of three strictly earlier source timestamps for same object; missing/expired/untrusted data neutral',
      reset='Trusted history cleared on untrusted identity/occlusion/overlap/jump; plain history uses all valid masks without identity or jump gate',
      timing='Commit once after each new initialized frontend keyframe finishes; per-source timestamps bind their own strictly earlier history; removed keyframes not double counted',
      trust='At least3 valid historical boxes; official reverse meanIoU>=.65,minIoU>=.20,coverage>=.75; chosen predictedIoU>=.35; object score>0; severe unresolved failures rejected',
      singleton='Only masks covering >=8 BA centers, eroded 1 full-resolution pixel; overlaps excluded from all groups',
      constraints='Effective native UBA factor stays in [0,1]; same-object aggregation is an approximation, not dense physical point correspondence'),
    mass_relative_tolerance=2e-6,
    coverage_gate=dict(min_trusted_mask_frame_fraction=.01,min_trusted_ba_area_fraction=.005,minimum_windows=3,
       stop_if='Fewer than3 windows have >=1% trusted object-frame observations and >=0.5% mean trusted BA-grid coverage; stop before trajectories'),
    tracking_coverage_gate=dict(min_nonidentity_edge_pixel_fraction=.001,minimum_windows=3,
       stop_if='After seed43 engineering batch and without GT scoring, fewer than3 trusted runs affect >=0.1% controlled edge-pixel visits'),
    development_gate=dict(overall_ATE_improvement_at_least_percent=3,qualified_windows_at_least=3,seeds_improved_per_window_at_least=2,
      mean_RPE15T_deterioration_at_most_percent=5,all_48_complete=True,trusted_must_beat_plain_and_uniform=True),
    schedule='Seed43 all16; engineering+intervention coverage gate; then seed44/45 remaining32; no intermediate GT scoring',
    pair_order='Rotate four arm order by (seed_index+window_index)%4',
    scoring='After all scheduled GPU trajectories terminate; full64 global Sim3 once; SE3, RPE1/15/60 and raw path ratio; GT never enters inference or adapter',
    failure_policy='Preserve first GPU OOM/nonfinite/initialization failure and stop dependent queue; no GPU retry, threshold search, window replacement, training or remote work',
    remote_connections=0,claim_limit='SENTRY-style U observation-weight adapter, not a calibrated dynamic detector or full native U objective replacement; four observed development windows')
for d in ['candidate/src','candidate/scripts','candidate/outputs','predictions','review','toolchain/tmp','toolchain/cache','toolchain/build']:(ROOT/d).mkdir(parents=True,exist_ok=True)
up=ROOT/'upstream/SENTRY'
commit=subprocess.check_output(['git','-C',str(up),'rev-parse','HEAD'],text=True).strip();assert commit==p['sam']['commit']
assert not subprocess.check_output(['git','-C',str(up),'status','--porcelain'],text=True).strip()
weight=ROOT/p['sam']['checkpoint'];assert weight.stat().st_size==156008466
assert sha(weight)==sha(ROOT/'weights/sam2.1_hiera_tiny.direct.pt')
write(ROOT/'PROTOCOL.json',p)
files={ROOT/'PROTOCOL.json',weight}
files.update(x for x in up.rglob('*') if x.is_file() and '.git' not in x.parts)
base=read(path('D:/aaa/GameCam-VO-U-ANYUP-PILOT-20261130/INPUT_LOCK.json'))
for r in base['files']:
    f=path(r['path'])
    if 'ANYUP-PILOT' in str(f).upper():continue
    assert f.stat().st_size==r['bytes'] and sha(f)==r['sha256'],str(f)
    files.add(f)
for w in p['windows']:
    m=manifest(w['window']);assert len(m['frames'])==64
    assert [f['rgb_id'] for f in m['frames']]==list(range(w['rgb_start'],w['rgb_start']+64))
rows=[dict(path=str(f.resolve()),bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(files,key=str)]
write(ROOT/'INPUT_LOCK.json',dict(status='FROZEN_BEFORE_GPU',files=rows,protocol_sha256=sha(ROOT/'PROTOCOL.json'),extension_sha256=EXT_SHA))
write(ROOT/'results/SOURCE.json',dict(repository=p['sam']['repository'],commit=commit,weight_sha256=sha(weight),weight_bytes=weight.stat().st_size,
  weight_download='https://hf-mirror.com/facebook/sam2.1-hiera-tiny/resolve/main/sam2.1_hiera_tiny.pt',official_origin='https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt',
  note='Official-origin direct requests failed TLS; matching proxy/direct mirror copies downloaded; checkpoint loaded weights_only and strict'))
print('FROZEN',len(rows),'protected files; max48 trajectories')
