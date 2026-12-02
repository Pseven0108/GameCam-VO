# Stage 2B-v4 Focused Route-2

Execute 16 seed43 runs: 8 frozen sequences x 2 new arms. Sole scientific
parent M3D_FocalFix; reuse frozen M3D_FocalFix and DA3_Direct references.
No parent reruns, no CUDA/C++ modifications or compilation, no online depth,
initialization, U/W, focal conversion, frontend or filler algorithm changes.
GAMECAM_SINGLE_PROCESS_TRACKING=1; existing remote RTX3090 environment only.
Always KEEP_REMOTE_ONLINE; never shut down, destroy, reboot or reallocate.

The adapter only replaces SLAM.backend. No DepthVideo.ba or droid_backends.ba
replacement is installed, including the observation layer. Final-only
sys.setprofile C-call observation records the frozen native argument-20
binding and metric flag at actual kernel invocations; restore any prior
profiler in finally. CPU AST integration verifies the direct cfg-to-CUDA
binding, and remote CPU rejection probes verify the actual pybind event.
Other read-only RGB, causal output and lossless storage observation retains
the parent protocol; causal emissions use the exact native frontend update
condition rather than online BA interception.

Shared CleanStatic: fixed pre-Final snapshots, mono in [0.020,5], native
uncertainty weight >=0.5, finite geometry >0.020, abs(log(m/d_pre))<=1.25.
Use frame static/nonsky >=0.45 where nonsky count >=64; if <3 frames pass,
disable only frame gate; if total kept pixels <64, fall back to static
nonsky pixels. Keep original v3 fallback ordering.

R2v4_M3D_SafeP1_Free12Gauge: masked cloned prior, metric=True,
gamma=min(base,0.005), dense_ba(7); save d_p1. Then restore prior pointer,
metric=False, gamma=0, dense_ba(12,save_edges_weights=False).

R2v4_M3D_WarmP1_DualFreeGauge: identical mask and gamma, dense_ba(4),
save d_p1. Then metric=False, gamma=0, dense_ba(7), then
dense_ba(12,save_edges_weights=False), retaining native reconstruction.

Both restore one exact global similarity from d_p1 using the shared gauge
mask, >=64 pixels, median(d_final/d_p1), clamp [0.05,20]. Divide disps and
disps_up, multiply w2c translations and set_dirty under lock before return,
save_video and filler. Finally restore original mono_disps storage/values,
gamma, metric flag, profiler and context, including every pass failure.

Pass scheduling, effective gamma, metric flag, agree=1.25, mask counts,
s_restore and final/pre disparity median ratio are logged. Local and remote
CPU checks must pass with CUDA uninitialized and no GT before GPU code seal.
First Snow034 run is the technical smoke and is one of the 16 matrix runs.

Before full-matrix PRE_GT_SEAL: no GT, no scored trajectory content/fitting,
no scoring source inspection/adaptation or GT-guided parameter changes.
Historical parent outputs may only be byte hashed. Freeze outputs and verify
every SHA256 before using the identical v3 scoring formulas/support protocol.
Preserve RPE and all 3 stages, own output + four-method intersection.

Exactly 14 numerical gates per arm: four real SE3 absolute limits (.024 m
Bonn/Walking, .45 m Downtown1, .32 m Downtown3); real SE3 and Sim3 <=1.05x
M3D_FocalFix on all four real sequences (8 checks); Night/Snow final/pre
disparity ratio in [0.85,1.15] (2 checks). Report VIPER changes individually
in game units. Keep Stage2C_started=false. If an arm passes 14/14, seal and
deliver first and report eligibility; do not execute an unspecified Stage2C.

The user's causal explanations motivating v4 are pre-registered hypotheses.
Increasing gamma changes the existing conditional damping coefficient; it
does not structurally restore eta where the frozen kernel uses m=1. No claim
that a root cause is proven is inferred from a single successful canary.

Deliver FINAL_REVIEW.md, GAMECAM_STAGE2B_V4_ROUTE2_CANARY_REVIEW.zip, full
metrics/evidence and a verified GitHub review packet. Expanded deliverables
belong under experiments/STAGE2B_V4_ROUTE2_CANARY_20261202/reviews/
stage2b-v4-route2-canary-20261202/. Finish with POWER_POLICY_FINAL_CHECK.json.
