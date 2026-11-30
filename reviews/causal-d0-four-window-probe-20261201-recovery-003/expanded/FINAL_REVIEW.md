# GAMECAM-VO — Four-window E1 (D=0) causal-scale probe

**Status: complete; exploratory evidence only.** The four local D=0 tracking runs completed and the sealed outputs were scored on CPU. No remote connection or new GPU run was used during scoring.

## What ran

The recovery attempt completed all four 64-frame windows at seed 43 on the local RTX 5060: Day `train_004_01658-01721` (52 keyframes), Night `train_010_00245-00308` (23), Rain `train_031_00042-00105` (34), and Snow `train_034_00956-01019` (20). All four D=0 interventions were recorded on initialized `FRONTEND_MAIN_LOOP_LOCAL_BA` calls; the intervention was restored after each call, and initialization retained the native metric-prior-on state. The actual counts are in `tables/D0_STAGE_AUDIT_SUMMARY.csv`.

The D0 treatment was the native `metric_depth_reg=False` switch during initialized frontend main-loop local BA only. The code then ran its normal Final Global BA and Trajectory Filler. The scale-output observer itself made **zero scale-target BA calls** in every window, so all scale candidates below are trajectory post-processing/replay; they were not fed into DROID-W optimization.

The four saved scale candidates were sealed before the scorer read GT. The scorer then checked 64 contiguous RGB IDs per window, the `camera_id = rgb_id - 1` mapping, and the frozen evaluation implementation. It wrote 40 full-trajectory metric rows and 32 paired online-keyframe rows. VIPER translation is reported in game-coordinate units, not metres.

## Main results

Path ratio is estimated path length divided by GT path length; 1.0 is exact path-length agreement. D0 candidate scales are applied after each run. Sim3 ATE is shape-oriented and is invariant to uniform translation scaling, so it is shown for the raw D1/D0 trajectories.

| Environment | Keyframes D1 → D0 | Raw path ratio D1 → D0 | D0 causal median | D0 damped + init MAD | D0 half-window gate | D0 offline final-map | Sim3 ATE D1 → D0 | Online adjacent-KF RPE D1 → D0 raw |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Day | 52 → 52 | 1.170 → 0.528 | 0.899 | 1.288 | 0.957 | 0.982 | 1.111 → 1.917 | 0.708 → 0.971 |
| Night | 28 → 23 | 0.155 → 0.131 | 0.142 | 0.267 | 0.131 | 1.063 | 30.958 → 17.648 | 5.658 → 5.400 |
| Rain | 35 → 34 | 0.773 → 0.353 | 0.646 | 0.400 | 0.353 | 1.002 | 1.817 → 1.569 | 0.893 → 1.139 |
| Snow | 20 → 20 | 0.807 → 0.779 | 0.883 | 1.006 | 1.040 | 1.077 | 0.023 → 0.023 | 0.317 → 0.372 |

The D0 raw Sim3 ATE improved in Night and Rain, worsened in Day, and was nearly unchanged in Snow. D0 also changed keyframe selection in Night (28→23) and Rain (35→34). With only one window per environment and one seed, this does not establish a repeatable treatment effect.

The causal raw-median replay moved D0 path ratios toward 1 in all four windows, but the adjacent-common-keyframe translation errors did not improve uniformly. The damped candidate overshot Day's path ratio to 1.288; the half-window gate fell back to scale 1.0 in windows lacking sufficient support. The offline final-map estimates approached unit path ratios, but they use the completed map and are not causal or online evidence.

## Interpretation

This run supports a limited observation: removing Metric3D depth regularization from the initialized frontend local BA changes keyframe retention and changes the final trajectory shape in a scene-dependent way. It does **not** show that D=0 plus the scale layer is a stable improvement. The scale candidates were generated after tracking and did not alter BA, pose updates, or keyframe selection. No candidate is selected as a winner from these four development windows.

The first score tables were retained but superseded after correcting the frame-count and adjacent-keyframe RPE definitions. Final claims use only `score_v2` outputs and the 18 passing CPU tests.

## Reproducibility and limits

- Frozen DROID-W source commit: `c3414af6047d06bafc1a6645d09f23247f3b2cdc`; seed 43; 64 frames; 640×360; stride 1; buffer 96; gamma_depth 0.01.
- Four D0 runs: 4/4 complete; no automatic retry within this recovery attempt; no remote connection; inference receipts report no GT reads.
- Scale outputs: `156` sealed files; the seal hash is `556c4e63c39167e52adc28949893db8d0b280c7db469407cbeb7ce8a511e7d85`.
- CPU scorer: `ef92c3c98dfed1f9ffe32e2819df128bfa681c9889ab3784ad2e88406e5593f1`; frozen evaluator: `224e84d2b038a47a01a41bd2e85c04e6b9e558324cdaa91967260390b6484fe7`.
- Four windows, one seed, fixed development samples; no cross-scene or multi-seed generalization claim.
- GT data and raw RGB/depth caches are not redistributed. Their sizes/hashes and frame-ID coverage are recorded in the redacted `GT_INPUT_LOCK.json`.

See `METHODOLOGY_AND_LIMITATIONS.md`, the CSV tables, and the two figures for definitions and diagnostics.
