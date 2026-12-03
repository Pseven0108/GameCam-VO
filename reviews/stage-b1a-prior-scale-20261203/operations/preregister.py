"""Freeze B1a settings and byte-verify parent artifacts without reading poses/GT."""
import hashlib,json,shutil,time
from pathlib import Path
from control import HERE,write
from protocol import *
from io_utils import sha

def main():
 c=HERE.parent/'STAGE2C_STANDARD_ROBUSTNESS_20261202'
 assert not (HERE/'PREREGISTRATION.json').exists()
 meta=json.loads((c/'INPUTS_FROZEN.json').read_text());meta['sequences']=[s for s in meta['sequences'] if s['sequence'] in SEQUENCES]
 assert len(meta['sequences'])==13;write(HERE/'INPUTS_FROZEN.json',meta)
 packs=json.loads((c/'INPUT_PACKAGES.json').read_text());packs['packages']=[r for r in packs['packages'] if r['sequence'] in SEQUENCES]
 for r in packs['packages']:r['remote_path']=INPUT_DATA+'/input_packages/inputs_'+r['sequence']+'.tar'
 write(HERE/'INPUT_PACKAGES.json',packs)
 vendored={}
 t=Path(r'D:\aaa\GameCam-VO-TASK011B\experiments\TASK011B')
 for n,source in [('reliability.py',t/'scripts/reliability.py'),('task011b_controller.py',t/'CADP_DR_EXPERIMENTAL_BRANCH/controller.py'),('depth_video_native.py',c/'source_reference/src/depth_video.py')]:
  shutil.copyfile(source,HERE/n);assert sha(HERE/n)==sha(source)
  vendored[n]=dict(source=str(source),sha256=sha(source))
 write(HERE/'VENDORED_SOURCE_SHA256.json',dict(files=vendored))
 old_seal=json.loads((c/'PRE_GT_SEAL.json').read_text());locked={r['path']:r for r in old_seal['files']}
 refs=[]
 for r in json.loads((c/'MATRIX_COMPLETE.json').read_text())['runs']:
  if r['sequence'] not in SEQUENCES or r['arm']!=PARENT or r['seed']!=43:continue
  folder=Path(r['directory']);files={}
  for p in sorted(folder.rglob('*')):
   if not p.is_file():continue
   prior=locked[str(p.resolve())];h=sha(p)
   assert p.stat().st_size==prior['bytes'] and h==prior['sha256'],str(p)
   files[p.relative_to(folder).as_posix()]=dict(bytes=p.stat().st_size,sha256=h)
  refs.append(dict(sequence=r['sequence'],arm=PARENT,seed=43,directory=str(folder),files=files))
  print('PARENT_BYTE_VERIFIED',r['sequence'],len(files),flush=True)
 assert len(refs)==13
 write(HERE/'HISTORICAL_REFERENCES.json',dict(runs=refs,reruns_required=[],GT_read=False,
  trajectory_content_read=False,parent_stage2c_seal_sha256=sha(c/'PRE_GT_SEAL.json')))
 write(HERE/'PREREGISTRATION.json',dict(task=HERE.name,substage='B1a',sequences=SEQUENCES,
  new_arms=NEW_ARMS,parent=PARENT,seeds=SEEDS,new_runs=39,reused_runs=13,
  online_phases=ONLINE_PHASES,final='NATIVE_FREE_7_PLUS_12',filler='NATIVE',geometry_enable=False,
  uniform_strength=.36,range_z0=3.,range_factor_floor=.05,range_floor_applies_to='range factor only',
  native_invalid_weight=0.,A5='verbatim TASK011B ValidityAwareMax; SymmetricRelative rank; native-confidence fallback',
  actual_mean_control_limitation='0.36 matches historical aggregate, not per-frame or per-sequence A5 mean; spatial causality not fully isolated',
  CUDA_recompile=False,U_W_changed=False,GT_read_before_all_output_seal=False,
  gates=dict(target_sequences=TARGET,target_stages=['online_keyframes','final_full'],
   target_scale='abs(log(alignment_scale_arm)) <= 0.90 * abs(log(alignment_scale_parent))',
   target_ATE='SE3_arm < SE3_parent on every target sequence and both stages',
   canary=CANARY,canary_stages=['online_keyframes','final_full'],canary_SE3_ratio_max=1.05,
   canary_Sim3_ratio_max=1.05,sitting_scale='0.5 <= arm/parent alignment_scale <= 2.0',
   viper_day_rain_snow_final_SE3_ratio_max=1.05,Night='Report only; no claim of solved geometry',
   direct_uniform_comparison='Report per-sequence A5/Range vs Uniform on same support; no aggregate-only winner',
   support='OWN_OUTPUT_SUPPORT and INTERSECTION_OF_ALL_FOUR_METHODS; three stages; aligned/raw RPE1/15'),
  B1b_started=False,B2_started=False,selection_after_B1a='User review required',
  B0_evidence='User attachment background; original B0 arrays not independently verified',time=time.time()))
 write(HERE/'POWER_POLICY_OVERRIDE.json',dict(policy='KEEP_REMOTE_ONLINE',shutdown=False,reboot=False,
  destroy_instance=False,latest_user_instruction='Keep remote online after experiment'))
 # Freeze scorer bytes only. Its source and GT are first opened after ALL52 seal.
 score_names=['score_stage2c.py','report_stage2c.py']
 write(HERE/'B1_FROZEN_SCORER_REFERENCE.json',dict(stage2c_directory=str(c),
  files={n:dict(path=str(c/n),sha256=sha(c/n)) for n in score_names},
  mathematical_metrics_unchanged=True,source_semantically_read=False))
 (HERE/'TASK_SPEC.md').write_text('Stage B1a: 39 new runs, 13 frozen parents. Init + main-loop prior strength only. Native U/W, Final BA and Filler. No B1b/B2. Keep remote online.\n',encoding='utf-8')
 print('B1A_PREREGISTERED',flush=True)

if __name__=='__main__':main()
