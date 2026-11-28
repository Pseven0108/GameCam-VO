# Frozen protocol V2

```json
{
  "task": "Local occlusion-aware cross-view prior consistency transfer",
  "reference": "MP-SfM fa49640862391437865b2fd89ca3db3e6948b63b, depthconsistency.py; concept transfer, not full SfM or calibrated covariance check",
  "source_droid_w": "c3414af6047d06bafc1a6645d09f23247f3b2cdc",
  "window": "VIPER Train Day004 RGB1658-1721",
  "frames": 64,
  "seed": 43,
  "image_hw": [
    360,
    640
  ],
  "stride": 1,
  "buffer": 96,
  "order": [
    "BASE",
    "A5",
    "CONSISTENCY_A5",
    "UNIFORM_A5"
  ],
  "gamma_depth": 0.01,
  "source_only": true,
  "compile_native": false,
  "raw_prior_unchanged": true,
  "scope": "Frontend main-loop Local BA, non-motion-only, metric_depth_reg true",
  "geometry_gauge": "Compare log(dm_i/d_i) to log(sample(dm_j)/projected(d_i)); invariant to a common map translation/depth scale. No scale is fitted and no prior target is changed.",
  "causality": "only graph neighbors with strictly older original timestamps; at most two nearest within15 RGB frames; no future inputs",
  "occlusion_relative_tolerance": 0.05,
  "geometry_relative_tolerance": 0.1,
  "prior_ratio_log_tolerance": "log(1.20)",
  "minimum_past_agreements": 2,
  "conflict_strength": 0.5,
  "missing_or_ambiguous_evidence": "identity strength1",
  "A5_combination": "a_total=a_A5*g; use existing A5 alpha/eta interpolation; this changes both prior and eta paths, not a strict robust loss.",
  "no_ground_truth_in_inference": true,
  "remote_connections": 0,
  "new_model_forwards": 0,
  "max_formal_local_runs": 4,
  "automatic_retries": false,
  "parameters_fixed_before_outcomes": true,
  "comparison": "CONSISTENCY_A5 vs A5 and vs UNIFORM_A5; no per-outcome parameter search",
  "local_deviations": [
    "WSL Torch2.7.1/cu128",
    "single-process native Tracker",
    "buffer96",
    "common cached priors/features",
    "no live viewer"
  ],
  "stop_on": "OOM, native error, missing64 poses, invalid field, inputs mutated; no automatic retry",
  "protocol_version": 2,
  "approved_plan": "BASE, A5, A5+cross-view gate, A5+same-state mass-matched uniform gate",
  "uniform_control": "Per source s=sum(m*a_A5*g)/sum(m*a_A5); a_uniform=a_A5*s. Preserve existing A5 spatial pattern. m=(mono_disps>0) exactly matches native CUDA. Empty or zero mass uses s=1. Both alternatives evaluated on own identical current BA input; independent trajectories may diverge.",
  "uniform_match_atol_relative": 2e-06,
  "evaluation_contract": {
    "primary": "ATE Sim3 RMSE on all 64 poses",
    "secondary": [
      "SE3 ATE",
      "RPE offset1 and15 translation/rotation",
      "raw path ratio",
      "keyframe identities/count",
      "negative disparities",
      "runtime/VRAM"
    ],
    "promotion": "Only a promising single-window candidate if Sim3 beats A5 and UNIFORM_A5, with no >10% deterioration in SE3 ATE, RPE rotation15, or abs(log(raw_path_ratio)) vs A5. No formal promotion or generalization from one Train window.",
    "tuning": "No GT or scores enter run/control. No parameter changes after outcomes."
  },
  "temporal_update": "Compute gate once at BA entry; hold fixed during both native inner iterations. Causal earlier graph neighbors only. History can already contain joint BA updates; not frozen-state causal effect.",
  "mean_matching_limitation": "Matches prior curvature mass, not the residual-weighted RHS, eta-weighted sum, or total regularization energy; those differences are part of spatial allocation. Cannot claim global equal-strength trajectories."
}
```
