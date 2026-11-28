# Local MP-SfM-inspired cross-view prior consistency pilot

Decision: **PROMISING_LOCAL_ONLY**. All four first-attempt local GPU runs completed 64/64 poses. This is one existing Train development window and one seed, not a formal improvement certificate.

## Direct results

| Arm | Sim3 ATE RMSE | SE3 ATE RMSE | Raw path / GT path | RPE15 rotation (deg) | Keyframes |
| --- | ---: | ---: | ---: | ---: | ---: |
| BASE | 1.128630 | 4.528211 | 1.167732 | 0.136281 | 52 |
| A5 | 0.775620 | 1.821102 | 1.055354 | 0.129192 | 52 |
| CONSISTENCY_A5 | 0.749082 | 1.837410 | 1.055973 | 0.127240 | 52 |
| UNIFORM_A5 | 0.762136 | 1.822574 | 1.055550 | 0.132249 | 52 |

Distances are VIPER game units; independent physical metre accuracy is not established. Each complete trajectory has one global Sim3 fit; RPE pairs are never separately rescaled. Lower ATE/RPE is better; a path ratio close to1 only describes path length, not trajectory correctness.

CONSISTENCY_A5 Sim3 ATE change vs A5: -3.421%. Change vs UNIFORM_A5: -1.713%. Negative changes indicate lower error. All secondary metrics and all four outcomes remain in FOUR_ARM_METRICS.csv.

SE3 ATE is slightly worse than A5 (1.837410 vs1.821102, about0.9%); raw path ratio is also marginally farther from1. RPE1/15 translation and RPE15 rotation are lower. This is not an across-all-metrics win. All four runs retained the exact same52 RGB keyframe identities, not merely the same count.

Historical local A5 controls scored0.759294 and0.759441; the current A5 is0.775620. Those are separate pilot results, not prespecified independent repeats of this candidate. This material variation prevents treating the current3.42% /1.71% differences as a stable or statistically established benefit. Their cause is not fully isolated; it must not be assigned solely to atomic reductions. The preregistered PROMISING_LOCAL_ONLY label means only that a separately approved replication may be justified, and never authorizes production promotion.

## What was tested

BASE used the installed original local DROID-W extension. A5 used the existing cached Native Confidence/Flip TTA strength. CONSISTENCY_A5 multiplied A5 by a conservative cross-view gate; UNIFORM_A5 multiplied A5 by one scalar per source frame, preserving A5's pre-existing spatial pattern. This uniform arm is a new local comparator, not the remote formal A7 arm.

Only Frontend main-loop Local BA was changed, including its predecision and retained-keyframe calls. Native initialization, second initialization, final BA and filler were left active and unchanged. Metric3D targets, native geometric weights, U updates, graph construction, keyframe selection rules and optimizer parameters were not replaced. The selected gate was held fixed during the two native inner BA iterations.

The candidate uses existing graph links to at most two strictly earlier frames within15 RGB frames. It projects the current geometric disparity into the earlier frames, excludes out-of-view, occluded and >10% geometry-inconsistent evidence, then compares the ratios of metric-prior disparity to geometric disparity. A >20% ratio disagreement in both earlier views sets g=0.5; missing/ambiguous evidence sets g=1. These thresholds were frozen before outcomes, with no tuning/retry.

This is a heuristic concept transfer from MP-SfM occlusion-aware depth consistency. It is not an exact reproduction of the paper's calibrated covariance consistency test, log-depth bundle adjustment, or full SfM pipeline. The paper's conflict-fraction threshold is not claimed as our per-pixel relative-error threshold.

## Matching contract and limits

For each source frame on the exact same BA input, m=(mono_disps>0), a=A5, s=sum(m*a*g)/sum(m*a). The spatial counterfactual is a*g and uniform is a*s. Empty/zero mass uses s=1. Both maps were computed and saved before the chosen native call.

Independent CPU validation passed 6330 per-source same-state comparisons. The tolerance was2e-6 relative mass, declared before GPU runs. Matching holds inside each actual run's own state; different runs can develop different poses, U and keyframes. This is a total-frontend comparison, not fixed-state causal isolation.

The prior term uses C=Cg+m*a_total*alpha+(1-m*a_total)*eta and b=bg-m*a_total*alpha*(d-dm), alpha=0.01. Matching unweighted prior mass does not match eta-weighted curvature, residual RHS, or complete objective energy. Spatial allocation can therefore change both prior and eta effects; this experiment cannot attribute a result to corrected pixel-depth accuracy alone.

Cross-view attenuated pixel-visit fractions: spatial arm 0.141714%, uniform arm's own counterfactual 0.140239%. Mean retained prior mass relative to A5: 0.999601 / 0.999591. Repeated BA pixel visits are diagnostic counts, not independent experiment samples.

## Validation and protection

- CPU synthetic projection, gauge, occlusion, matching and adapter tests:44/44 PASS.
- Frozen upstream Git blobs: 208 checked; shared weights:3 unchanged.
- Protected existing files:389 unchanged. Frozen runtime files:14 unchanged.
- Same-state native/A5 endpoint checks:21 tolerance comparisons passed, live tensors/RNG unchanged. Native U floating reductions are not guaranteed bitwise deterministic.
- Established offline scorer comparisons:32 passed. Native YAMLs agree except output paths.
- Four new full local runs, zero retries, no new Metric3D/FiT3D prior forwards, no CUDA compilation. The native tracking network did run.
- No SSH connection, no remote file/process change, no shutdown/restart, no visibility/Git change or GitHub publication.

## Local protocol and research limits

VIPER Train Day004 RGB1658-1721, Camera=RGB-1,64 frames,640x360,stride1,seed43. RTX5060, WSL Torch2.7.1/cu128, native single-process Tracker and buffer96 with no capacity event. Cached original Metric3D/FiT3D results use the previously documented local SDPA backend. These common local deviations are not equivalent to remote buffer500/multiprocess/formal results. Live visualization was not started.

One short Train window cannot establish generalization or significance. Native U atomic reductions permit small repeat differences. Occlusion and current-map checks are self-consistency tests, not independent depth GT. Full BA projection inputs were not stored at every call; saved maps and decision receipts support mass/causality audits, while projection correctness has synthetic CPU coverage. No claim that a rejected pixel is truly wrong is made.

Frozen protocol field naming clarification: new_model_forwards=0 refers to cached prior/feature models, not the tracking network. minimum_past_agreements=2 names agreement of the two *conflict votes*, meaning both earlier views must disagree with the source prior ratio. The exact executable criterion is n>=2 and bad>=2. These are documentation clarifications, not post-outcome algorithm changes; the frozen JSON is preserved byte-for-byte.

## Next decision

No production integration is performed. If this window is promising, a separately frozen held-out, paired multi-window/seed study is still required. Otherwise preserve this negative/neutral result and do not expand this module or tune its thresholds on the scored window. Remote experiments remain untouched.

## Review contents

Start with this report, PROTOCOL.md, candidate/evaluation/FOUR_ARM_METRICS.csv, SAME_STATE_MASS_MATCH_CHECKS.csv, and FINAL_VALIDATION.json. All raw run logs, exported trajectories, native states, per-call gate maps, frozen runtime snapshots, source and CPU tests are included. Raw JPEG datasets, original camera GT files, weights and compiled environments are excluded; their identities/paths are retained for authorized reproduction.
