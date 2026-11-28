# Interpretation boundaries

This is an authorized local development screen, not the remote TASK011E run or a new official evaluation. No SSH connections or messages to the main experiment are made.

- Data: one VIPER Train Day004 development window, RGB1658–1721, original 64 JPEGs, CameraFrame=RGBFrame−1, stride1, seed43, common 640×360 Tracker images/K. Offline pose GT is used only after inference for scoring, never for module coefficients, alignment or parameter selection.
- All arms use local buffer96 with no eviction/capacity event, single-process native Tracker, existing cached FiT3D, no online viewer, local Torch2.7.1/cu128 for BA. These are declared local differences from the remote formal protocol.
- Original baseline means original DROID-W algorithms within that common local execution protocol. It is not an author-paper reproduction or an exact numerical copy of the remote run.
- Model-cache inference happens in the Windows local Torch2.15/cu132 process, separately from WSL BA. UniDepth uses official FP16 infer; VDA uses its actual default CUDA autocast dtype recorded in receipts. These numerical backends are not guaranteed equivalent to the remote CUDA11.8 environment.
- UniDepth/VDA replace Metric3D priors throughout initialization and tracking. Their own reliability candidate acts only in frontend main-loop local BA. This is total replacement effect, not a fixed-initialization/direct-BA effect. Metric3D confidence is never presented as replacement-model confidence.
- A5 is the preserved TASK011B `ValidityAwareMax` coefficient map (Metric3D native score + valid flip disagreement), not a new uncertainty estimator. Uniform controls match their own current prior-support coefficient mass, not total curvature, residual energy or another arm's trajectory state.
- Native U/UBA and final BA/Filler remain active. CUDA floating-point reductions can vary between runs; one run per arm cannot establish significance. Previous local controls provide variability context, not independent formal repetitions.
- Sim3 ATE measures trajectory shape after one global similarity fit; SE3 ATE/raw path ratio expose scale effects. VIPER translation units are reported as game units, without claiming physical metres. There is no admitted pixelwise VIPER depth GT, so no depth-accuracy or confidence-calibration claims.
- JDSA is an auxiliary, modified schedule transferring specific author concepts into DROID-W. The original CUDA BA binary and arithmetic are unchanged. This is not a claim of reproducing DROID-Splat or HI-SLAM2.
- Scalix cannot be counted as integrated without actual verifiable trained heads/weights. There is no detector/head training in this task.
- No GT-guided retuning or automatic model-workload retries. A pre-model import-name conflict is preserved separately as BASE_001; BASE_002 is the first executed Tracker control.

No public upload is performed under this side task. Results and a verified review package are delivered locally.
