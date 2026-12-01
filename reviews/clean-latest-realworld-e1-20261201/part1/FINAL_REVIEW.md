# Clean-latest CPU replay — four VIPER development windows

All predictions were sealed before the independent score_v2 GT scorer read GT. No new GPU run, model inference, BA write or parameter tuning was performed in Part 1. The source RECOVERY-003 outputs and score_v2 are preserved.

The first main-loop observation is skipped. Only supported windows with between-frame log MAD <= 0.11486409730327682 update the timestamp-keyed latest-value history. All 64-frame history is retained; there is no per-step 5% ramp limit.

## D0 online keyframe results

| Environment | Method | SE3 ATE | Path ratio |
|---|---|---:|---:|
| Day | RAW | 12.52196 | 0.57831 |
| Day | CAUSAL_RAW_MEDIAN | 11.26402 | 0.59934 |
| Day | CAUSAL_DAMPED_GATED_INIT_MAD | 10.36070 | 0.65915 |
| Day | CAUSAL_CLEAN_LATEST_MEDIAN | 4.27379 | 0.90791 |
| Night | RAW | 24.45998 | 0.16090 |
| Night | CAUSAL_RAW_MEDIAN | 25.70668 | 0.12863 |
| Night | CAUSAL_DAMPED_GATED_INIT_MAD | 25.85846 | 0.14711 |
| Night | CAUSAL_CLEAN_LATEST_MEDIAN | 22.40686 | 0.34915 |
| Rain | RAW | 7.21099 | 0.38508 |
| Rain | CAUSAL_RAW_MEDIAN | 6.00516 | 0.49180 |
| Rain | CAUSAL_DAMPED_GATED_INIT_MAD | 8.56929 | 0.27350 |
| Rain | CAUSAL_CLEAN_LATEST_MEDIAN | 3.09526 | 0.81151 |
| Snow | RAW | 2.08582 | 0.78682 |
| Snow | CAUSAL_RAW_MEDIAN | 2.01113 | 0.80178 |
| Snow | CAUSAL_DAMPED_GATED_INIT_MAD | 0.28188 | 0.97118 |
| Snow | CAUSAL_CLEAN_LATEST_MEDIAN | 0.21681 | 0.97954 |

## Interpretation

Clean-latest improves the D0 online-keyframe ATE in all four development windows compared with the original damped/MAD-gated filter. Day terminal-scale overshoot is reduced; Rain no longer remains locked near 1.134. Night still has substantial under-scale/shape error. This is diagnostic evidence on the same development windows, not an independent test or a universal success claim.

For the final 64-frame trajectory, using the terminal causal scale as a single uniform multiplier is an offline post-processing diagnostic. It does not reconstruct the online stream. The online stream instead scales newly emitted translation increments, has possible initialization latency, and can change exported online trajectory shape even though native BA states and rotations remain unchanged.

VIPER translations use game-coordinate units. UniDepth/VO agreement does not independently establish metre accuracy.

The optional damped variant was not added; the requested median rule was evaluated without post-GT tuning.

## D1 / D0 matched clean-latest view

These rows use each arm's true emitted keyframe support; keyframe sets can differ between arms. They do not isolate a fixed-input BA effect.

|Environment|Arm|Online SE3 ATE|Online Sim3 ATE|Raw path ratio|Maximum added latency (RGB frames)|
|---|---|---:|---:|---:|---:|
|Day|D1|3.65060|2.06229|0.88729|2|
|Day|D0|4.27379|2.00787|0.90791|2|
|Night|D1|26.09832|20.74270|0.07750|4|
|Night|D0|22.40686|15.54616|0.34915|11|
|Rain|D1|5.98244|3.55308|0.45984|5|
|Rain|D0|3.09526|2.38603|0.81151|16|
|Snow|D1|0.79664|0.10243|0.92389|24|
|Snow|D0|0.21681|0.02809|0.97954|9|

Better SE3 does not imply unchanged shape: D1 Day Sim3 ATE changes from 1.81094 (RAW) to 2.06229 (clean-latest). Increment-wise scale adjustment can alter shape. Delayed initialization is explicit; no missing pose is interpolated.
