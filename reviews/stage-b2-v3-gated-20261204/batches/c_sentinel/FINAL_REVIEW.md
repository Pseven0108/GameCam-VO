# Stage B2-v3 sentinel · ArmB2c_Q50x2_F45_Sat12Q85_Consensus

8 new runs and 8 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 16 frozen historical trajectories.

This arm uses the valid depth median Q50, range multiplier 2.0 , weight floor 0.45, normalization quantile 0.85 and saturation constant 0.12. Pass 1 retains the continuous CleanStatic mask and GentleCap compensation. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**FAIL** · 5/8 sentinel runs and 8/11 numeric checks passed.

Zero margin fails the sentinel screen. The Downtown4 Sim3 upper bound is the exact product 1.04 × 0.3001.

## Sentinel checks

| Sequence | Seed | Measure | Value | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- |
| downtown5 | 43 | se3_ate_rmse | 0.7992309 | — | 0.7512 | FAIL |
| downtown5 | 43 | sim3_ate_rmse | 0.2500848 | — | 0.272475 | PASS |
| downtown7 | 43 | se3_ate_rmse | 0.7711744 | — | 0.72 | FAIL |
| downtown7 | 43 | sim3_ate_rmse | 0.0591422 | — | 0.168 | PASS |
| downtown4 | 45 | se3_ate_rmse | 0.2561343 | — | 0.3175 | PASS |
| downtown4 | 45 | sim3_ate_rmse | 0.2546107 | — | 0.312104 | PASS |
| Night010 | 43 | final_over_pre_median_ratio | 0.9786655 | 0.85 | 1.15 | PASS |
| Night010 | 44 | final_over_pre_median_ratio | 0.9997178 | 0.85 | 1.15 | PASS |
| Night010 | 45 | final_over_pre_median_ratio | 1.0013092 | 0.85 | 1.15 | PASS |
| bonn_balloon | 45 | se3_ate_rmse | 0.0280921 | — | 0.0282 | PASS |
| walking_halfsphere | 45 | se3_ate_rmse | 0.0196308 | — | 0.01946 | FAIL |

## Full trajectory comparison

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown5 | 43 | 0.751241 / 0.259539 | 0.647402 / 0.239268 | 0.799231 / 0.250085 |
| downtown7 | 43 | 0.725313 / 0.166663 | 0.815081 / 0.053946 | 0.771174 / 0.059142 |
| downtown4 | 45 | 0.317476 / 0.300115 | 0.249076 / 0.237660 | 0.256134 / 0.254611 |
| Night010 | 43 | 34.861374 / 20.920543 | 34.605978 / 28.587256 | 33.841413 / 26.820889 |
| Night010 | 44 | 35.028484 / 21.371371 | 34.248549 / 21.623061 | 34.947095 / 34.213960 |
| Night010 | 45 | 34.696617 / 14.225643 | 33.723605 / 15.993372 | 34.293941 / 28.494514 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | 0.027520 / 0.026061 | 0.028092 / 0.026283 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | 0.026831 / 0.015470 | 0.019631 / 0.015508 |

## Final BA diagnostics

| Sequence | Seed | Pass 1 gamma | Pass 1 mean strength | Top25 estimate | CleanStatic estimate | Applied scale | Final / pre disparity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 45 | 0.001000 | 0.85681 | 1.00376 | 1.00135 | 1.00000 | 0.99416 |
| downtown4 | 45 | 0.010000 | 0.82757 | 0.99812 | 0.99137 | 1.00000 | 0.98565 |
| downtown5 | 43 | 0.010000 | 0.82413 | 1.00109 | 0.99633 | 1.00000 | 0.99675 |
| downtown7 | 43 | 0.010000 | 0.82876 | 0.99705 | 0.98420 | 1.00000 | 0.94422 |
| Night010 | 43 | 0.010000 | 0.81005 | 1.42099 | 2.16676 | 2.16676 | 0.97867 |
| Night010 | 44 | 0.010000 | 0.80995 | 1.26751 | 2.32782 | 2.32782 | 0.99972 |
| Night010 | 45 | 0.010000 | 0.81043 | 1.26369 | 2.09119 | 2.09119 | 1.00131 |
| walking_halfsphere | 45 | 0.001000 | 0.79287 | 0.99190 | 0.98316 | 1.00000 | 0.96854 |

## Reproducibility and runtime

96 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 56 weighted Final calls and 96 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. The remote idle and ownership checks are retained with the delivery evidence.
