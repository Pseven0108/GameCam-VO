"""Write the approved finite protocol before inspecting new outputs."""
from anyup_utils import ROOT, write

day = 'D:/aaa/GameCam-VO-DROID-SPLAT-CANDIDATE/candidate'
cross = 'D:/aaa/GameCam-VO-DEPTH-CROSS-WINDOW-20261129/candidate'
windows = []
for env, name, start, base in [('Day','train_004_01658-01721',1658,day),
                               ('Night','train_010_00245-00308',245,cross),
                               ('Rain','train_031_00042-00105',42,cross),
                               ('Snow','train_034_00956-01019',956,cross)]:
    windows.append(dict(environment=env, window=name, rgb_start=start, frames=64,
                        data=base+'/data/'+name, cache=base+'/cache/'+name))
assert not (ROOT / 'PROTOCOL.json').exists()
write(ROOT / 'PROTOCOL.json', dict(
    study='NATIVE_U_FEATURE_RECONSTRUCTION_ANYUP_LOCAL_PILOT', date='2026-11-30',
    authorization='User approved four environments x three seeds x two arms on local CPU/RTX5060',
    windows=windows, seeds=[43,44,45], arms=['BASE_U','ANYUP_U'], max_tracking_runs=24,
    selection='Four previously observed development windows; not held-out testing or 12 independent scenes',
    schedule='seed43 all four windows paired; if engineering passes, seed44 then seed45; no intermediate GT scoring',
    pair_order='alternate BASE/ANYUP by (seed_index+window_index)%2, fixed before outputs',
    frames=64, tracking_hw=[360,640], stride=1, buffer=96, gamma_depth=0.01, A5=False,
    feature_input=dict(backbone='FiT3D dinov2_reg_small_fine existing cached features', shape_HWC=[25,45,384], dtype='float32'),
    baseline='Native bilinear 25x45->360x640, align_corners=False, then [3::8,3::8]',
    anyup=dict(model='anyup original single-backbone checkpoint', source_commit='351807a9c4287368732cc247f26c7c81c9139af4',
               use_natten=False, training=False, batch=1, dtype='FP32', autocast=False, q_chunk_size=1024,
               input_rgb='Exact native cv2 decode, BGR->RGB, resize 640x360, [0,1], ImageNet normalization',
               output_hw=[360,640], final_grid='[:,3::8,3::8] ->384x45x80', cache='Offline per-image, all 256 frames; no future context',
               scope='Replace all feature-reconstruction assignments, including initialization and filler; native U equations/updates retained'),
    unchanged='DROID matching network, depth prior, native BA extension and configuration; filler native U interpolation retained',
    local_backend='AnyUp Windows PyTorch FP32 offline cache; native DROID WSL existing torch2.7 cu128; no compilation or installs',
    scoring='CPU only after all GPU trajectories terminate; one global Sim3 fit per full64 trajectory; same scale RPE1/15/60; SE3/raw path ratio also reported',
    units='VIPER game units; not asserted metres',
    aggregation='Per-window mean of three paired percent changes, then equal-weight mean over four windows; also absolute per-seed/per-window metrics',
    development_gate=dict(overall_mean_paired_ATE_improvement_percent_at_least=3.0,
                          windows_with_mean_ATE_improvement_at_least=3,
                          seeds_improved_within_each_counted_window_at_least=2,
                          equal_window_mean_RPE15_translation_deterioration_percent_at_most=5.0,
                          all_24_complete_required=True, other_regressions='Always reported for review; this gate is not statistical or generalization proof'),
    admission=['CPU shape/coordinate/identity/lock checks', 'one real Day frame AnyUp GPU smoke, finite output and measured peak/time',
               'native import/extension hash and identity-reconstruction admission without tracking'],
    failure_policy='Preserve first error and stop dependent GPU work; no automatic GPU retry, precision change, threshold search, window replacement or additional runs',
    stop_conditions=['OOM or nonfinite', 'initialization failure', 'source/weight/input identity drift', 'D: free space below10GiB', 'insufficient free VRAM'],
    other_local_work='Wait for existing local native experiment before GPU admission; never terminate other processes',
    claim_limit='Measures end-to-end feature-reconstruction replacement; does not isolate U causality or calibrate risk against dense true pixel error',
    remote_connections=0))
print('PROTOCOL_WRITTEN', flush=True)
