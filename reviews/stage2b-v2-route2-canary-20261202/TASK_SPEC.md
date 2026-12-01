# Stage 2B-v2 approved canary

8 frozen sequences, 3 arms, seed 43; reuse Stage 2A baselines. No Stage 2C.

Arms: R2v2_M3D_FinalOnly; R2v2_M3D_PostInitMaskFinal;
R2v2_DA3_PostInitMaskFinal. The FinalOnly arm applies only physical cleaning.

Use the frozen Stage 2B source, environment, RGB, K, weights, precision, U/W,
filler, frontend and BA extension unchanged. Copy the prior adapter byte-for-byte.

Rename _kf_ba_steps to _kf_fe_steps. Count completed, non-motion-only BA calls
only outside INITIALIZATION phases (main frontend and final BA). Initialization
conflict is always zero. Physical validity is isfinite(mono) & (mono > 0) &
(mono <= 5.0). Enable conflict only after 3 counted calls. Keep active flow
w_mean > 0.05, abs(log(mono/disp)) > 0.50, and at least 3 contributing frames.
Use sky = (disp < 0.020) & (mono > 1.5 * disp). Remove ScaleTether entirely.

Final BA keeps metric_depth_reg True. dense_ba(7) uses min(base_gamma,0.001),
then dense_ba(12,save_edges_weights=False) uses min(base_gamma,0.0004).
Restore base_gamma and old_metric in finally; keep the [1e-4,50.0] clamp.

CPU checks must pass before any GPU workload, including initialization steps
2--24, counts 0--2 vs >=3, and actual native BA argument dispatch for both
final passes. First matrix run is train_034 with M3D_PostInitMaskFinal.
Stop if smoke fails; preserve evidence without GT-based changes.

Before a matrix-wide PRE_GT_SEAL.json SHA256 seal, do not read GT, prediction
trajectory content, or independent scoring source; do not add/modify scoring
logic. Existing scoring files may only be byte hashed. After sealing, report
full and common support comparisons vs Stage 2A and the M3D mask attribution.
Preserve the Stage 2B registered numerical gates. No Stage 2C is authorized.

Latest user instruction: after the experiment and preservation/return of its
results, execute shutdown through the remote terminal. Earlier keep-online
instructions are superseded. Do not shut down during an active run or transfer.
