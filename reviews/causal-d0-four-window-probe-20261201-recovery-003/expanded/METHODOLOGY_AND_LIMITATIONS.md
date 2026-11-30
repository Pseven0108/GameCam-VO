# Method and limitations

## Frozen comparison

- DROID-W source: `c3414af6047d06bafc1a6645d09f23247f3b2cdc`.
- Seed: 43; four 64-frame VIPER development windows; 640×360; stride 1; buffer 96; `gamma_depth=0.01`.
- D0 toggled only `metric_depth_reg` during initialized frontend main-loop local BA. Stage receipts verify the intervention was active for the logged D0 calls, then restored; initialization remained native.
- The native run continued through its normal Final Global BA and Trajectory Filler.
- Scale replay methods and settings were fixed in the phase protocol before GT scoring. The scale outputs were sealed before GT was read.

## Scale output methods

- `RAW`: no scale change.
- `CAUSAL_RAW_MEDIAN`: causal event replay using the frozen past-keyframe median rule.
- `CAUSAL_DAMPED_GATED_INIT_MAD`: causal replay with frozen damping and initialization MAD gate.
- `CAUSAL_DAMPED_GATED_INIT_MAD_HALF`: the same candidate with the frozen first/second-half agreement gate.
- `OFFLINE_GLOBAL_SCALE`: post-run scale estimated from the completed map and cached monocular priors; it does not use GT, but it is explicitly non-causal.

All four are applied to saved trajectories about the initial camera-position origin. **None is inserted into native BA** (`target_ba_calls=0` in all D0 attempts). Thus RPE/SE3 changes are post-run scale effects, not evidence of optimization improvement.

## Metrics

- Sim3 ATE: one global similarity alignment per 64-frame trajectory; useful for path shape, not scale accuracy.
- SE3 ATE and path ratio: no scale fitted to the estimated trajectory.
- Raw RPE offsets 1/15/60: original RGB frame offsets in game-coordinate units.
- Online adjacent-KF RPE: pairs adjacent in the retained common-keyframe sequence, even when RGB IDs are not consecutive. The exact common IDs, pair counts and median RGB gap are in `ONLINE_PAIRED_METRICS.csv`.
- Keyframe ATE/RPE is kept separate from the 64-frame final trajectory metrics.

## Scope limits

One window per weather and one seed do not support significance or generalization. D0 can alter the front-end state and keyframe selection; D0/D1 are not a fixed-state direct-effect comparison. The online scale replay reprocesses logged emissions after the run and does not send scale corrections back to tracking. The offline final-map estimate has access to the completed map and is only a diagnostic. VIPER translations are not claimed to be metres.
