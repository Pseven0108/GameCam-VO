# Stage B2-v2 sentinel · ArmB2a_Q50_Floor35_Consensus

7 new runs and 7 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 14 frozen historical trajectories.

This arm uses the valid depth median Q50, range multiplier 1.5 and weight floor 0.35. Pass 1 retains the continuous CleanStatic mask and GentleCap compensation. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**FAIL** · 6/7 sentinel runs and 8/9 numeric checks passed.

Zero margin fails the sentinel screen. The Downtown4 Sim3 upper bound is the exact product 1.04 × 0.3001.

## Sentinel checks

| Sequence | Seed | Measure | Value | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- |
| downtown5 | 43 | se3_ate_rmse | 0.9661718 | — | 0.7512 | FAIL |
| downtown5 | 43 | sim3_ate_rmse | 0.2444223 | — | 0.272475 | PASS |
| downtown4 | 45 | se3_ate_rmse | 0.2799865 | — | 0.3175 | PASS |
| downtown4 | 45 | sim3_ate_rmse | 0.2772997 | — | 0.312104 | PASS |
| Night010 | 43 | final_over_pre_median_ratio | 1.0913088 | 0.85 | 1.15 | PASS |
| Night010 | 44 | final_over_pre_median_ratio | 1.0647198 | 0.85 | 1.15 | PASS |
| Night010 | 45 | final_over_pre_median_ratio | 1.0436317 | 0.85 | 1.15 | PASS |
| bonn_balloon | 45 | se3_ate_rmse | 0.0281477 | — | 0.0282 | PASS |
| walking_halfsphere | 45 | se3_ate_rmse | 0.0189628 | — | 0.01946 | PASS |

## Full trajectory comparison

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown5 | 43 | 0.751241 / 0.259539 | 0.647402 / 0.239268 | 0.966172 / 0.244422 |
| downtown4 | 45 | 0.317476 / 0.300115 | 0.249076 / 0.237660 | 0.279986 / 0.277300 |
| Night010 | 43 | 34.861374 / 20.920543 | 34.605978 / 28.587256 | 34.672225 / 32.877466 |
| Night010 | 44 | 35.028484 / 21.371371 | 34.248549 / 21.623061 | 34.186359 / 27.045240 |
| Night010 | 45 | 34.696617 / 14.225643 | 33.723605 / 15.993372 | 34.357834 / 30.943008 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | 0.027520 / 0.026061 | 0.028148 / 0.026134 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | 0.026831 / 0.015470 | 0.018963 / 0.015601 |

## Final BA diagnostics

| Sequence | Seed | Pass 1 gamma | Pass 1 mean strength | Top25 estimate | CleanStatic estimate | Applied scale | Final / pre disparity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 45 | 0.001069 | 0.46764 | 1.00409 | 1.00181 | 1.00000 | 0.99284 |
| downtown4 | 45 | 0.010000 | 0.43428 | 1.00062 | 0.99802 | 1.00000 | 0.99522 |
| downtown5 | 43 | 0.010000 | 0.44630 | 1.00124 | 0.99833 | 1.00000 | 0.99948 |
| Night010 | 43 | 0.010000 | 0.38710 | 1.42941 | 2.33975 | 2.33975 | 1.09131 |
| Night010 | 44 | 0.010000 | 0.38749 | 1.46866 | 2.45034 | 2.45034 | 1.06472 |
| Night010 | 45 | 0.010000 | 0.38734 | 1.47037 | 2.51191 | 2.51191 | 1.04363 |
| walking_halfsphere | 45 | 0.001247 | 0.40081 | 0.99112 | 0.98674 | 1.00000 | 0.96896 |

## Reproducibility and runtime

84 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 49 weighted Final calls and 84 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. The remote idle and ownership checks are retained with the delivery evidence.
