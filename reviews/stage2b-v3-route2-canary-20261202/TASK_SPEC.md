# Stage 2B-v3 Focused Route-2 Canary

Authorized matrix: seed 43, two final-only arms, eight frozen Stage-2B
sequences; 16 runs. Sole scientific parent M3D_FocalFix. DA3_Direct may
appear only as an existing reference; neither parent is rerun.

Online tracking and both initializations are exactly the frozen M3D_FocalFix
pipeline. No online cleaning, PixelConflictMask, ScaleTether, or added clamp.
Only SLAM.backend is changed by ba_adapter.install. All CUDA/C++ binaries,
source, dependencies, weights, input RGB/K, U/W, and filler remain frozen.
Use GAMECAM_SINGLE_PROCESS_TRACKING=1.

R2v3_M3D_CleanPass1_FreePass2Gauge: fixed CleanStatic Pass-1 mask; 7 final
iterations at min(base_gamma,.001), then 12 prior-free iterations (gamma=0,
metric_depth_reg=False), then the specified single exact similarity gauge
restore of disps, disps_up, and w2c translations, before backend returns.

R2v3_M3D_CleanMicroTail: identical Pass 1; IRLS re-filter at abs(log(m/d))<=.40
with the <64-pixel fallback; 12 iterations at min(base_gamma,.00008).

CleanStatic uses native U (w_uncer>=.5), mono disparity [.020,5], pre-final
geometry>.020, log agreement<=.50, >=64 nonsky denominator and >=.45 static
frame fraction. Disable only the frame gate if <3 frames pass. If the whole
result has <64 pixels, fall back to nonsky & static per pixel.

The owning frozen implementation names disps_sens as mono_disps, and stores
gamma_metric_depth in cfg['tracking']['uncertainty_params']['gamma_depth'].
Use these actual solver inputs, and restore prior storage/values, coefficient,
and metric_depth_reg in finally, including either pass failure.

Local and remote synthetic CPU integration tests must pass before GPU. The
first planned run on Snow034 is a technical smoke test: stop on numeric,
protocol, restoration, or artifact failure. No GT-based tuning/retries.
Numeric outcome gates are evaluated only after all 16 outputs are sealed.

Before matrix-wide PRE_GT_SEAL.json, do not semantically read GT, prediction
pose arrays/trajectory text, or scorer source, nor add/modify scoring logic.
Byte hashing frozen scorers and prior reference artifacts is permitted.
After sealing use the frozen Stage2B-v2 metrics and full/common supports.

Real gates: final SE3 <=1.05x M3D_FocalFix and absolute caps Bonn/Walking .024m,
Downtown1 .45m, Downtown3 .32m; final Sim3 <=1.05x parent on all four.
Snow034/Night010 final/pre disparity ratio in [.85,1.15]. Report VIPER
per-sequence SE3 and abs(log scale) changes in game units separately.
Stage2C_started remains false; no new stage is executed by this canary.

Preserve POWER_POLICY_OVERRIDE.json semantics: keep the remote instance
ONLINE after experiment, analysis, packaging, and verification. Never shut down.

Deliver expanded reviews/stage2b-v3-route2-canary-20261202/ and
GAMECAM_STAGE2B_V3_ROUTE2_CANARY_REVIEW.zip with integrity evidence.
