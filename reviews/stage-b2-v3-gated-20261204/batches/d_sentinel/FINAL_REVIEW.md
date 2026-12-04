# Stage B2-v3 sentinel · ArmB2d_Q50x25_F60_Sat07Q80_Consensus

8 new runs and 8 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 16 frozen historical trajectories.

This arm uses the valid depth median Q50, range multiplier 2.5 , weight floor 0.6, normalization quantile 0.8 and saturation constant 0.07. Pass 1 retains the continuous CleanStatic mask and GentleCap compensation. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**FAIL** · 5/8 sentinel runs and 8/11 numeric checks passed.

Zero margin fails the sentinel screen. The Downtown4 Sim3 upper bound is the exact product 1.04 × 0.3001.

## Sentinel checks

| Sequence | Seed | Measure | Value | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- |
| downtown5 | 43 | se3_ate_rmse | 0.7813372 | — | 0.7512 | FAIL |
| downtown5 | 43 | sim3_ate_rmse | 0.2448781 | — | 0.272475 | PASS |
| downtown7 | 43 | se3_ate_rmse | 0.7623346 | — | 0.72 | FAIL |
| downtown7 | 43 | sim3_ate_rmse | 0.0596474 | — | 0.168 | PASS |
| downtown4 | 45 | se3_ate_rmse | 0.2574812 | — | 0.3175 | PASS |
| downtown4 | 45 | sim3_ate_rmse | 0.2553257 | — | 0.312104 | PASS |
| Night010 | 43 | final_over_pre_median_ratio | 1.0370306 | 0.85 | 1.15 | PASS |
| Night010 | 44 | final_over_pre_median_ratio | 1.0314107 | 0.85 | 1.15 | PASS |
| Night010 | 45 | final_over_pre_median_ratio | 1.0034429 | 0.85 | 1.15 | PASS |
| bonn_balloon | 45 | se3_ate_rmse | 0.0283592 | — | 0.0282 | FAIL |
| walking_halfsphere | 45 | se3_ate_rmse | 0.0193771 | — | 0.01946 | PASS |

## Full trajectory comparison

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown5 | 43 | 0.751241 / 0.259539 | 0.647402 / 0.239268 | 0.781337 / 0.244878 |
| downtown7 | 43 | 0.725313 / 0.166663 | 0.815081 / 0.053946 | 0.762335 / 0.059647 |
| downtown4 | 45 | 0.317476 / 0.300115 | 0.249076 / 0.237660 | 0.257481 / 0.255326 |
| Night010 | 43 | 34.861374 / 20.920543 | 34.605978 / 28.587256 | 35.016541 / 34.507038 |
| Night010 | 44 | 35.028484 / 21.371371 | 34.248549 / 21.623061 | 33.822055 / 21.197057 |
| Night010 | 45 | 34.696617 / 14.225643 | 33.723605 / 15.993372 | 34.619221 / 32.598727 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | 0.027520 / 0.026061 | 0.028359 / 0.026206 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | 0.026831 / 0.015470 | 0.019377 / 0.015525 |

## Final BA diagnostics

| Sequence | Seed | Pass 1 gamma | Pass 1 mean strength | Top25 estimate | CleanStatic estimate | Applied scale | Final / pre disparity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 45 | 0.001000 | 0.90347 | 1.00653 | 1.00435 | 1.00000 | 0.99736 |
| downtown4 | 45 | 0.010000 | 0.88686 | 0.99703 | 0.99086 | 1.00000 | 0.98484 |
| downtown5 | 43 | 0.010000 | 0.88702 | 1.00069 | 0.99595 | 1.00000 | 0.99617 |
| downtown7 | 43 | 0.010000 | 0.88584 | 0.99345 | 0.97982 | 1.00000 | 0.93832 |
| Night010 | 43 | 0.010000 | 0.87592 | 1.35218 | 2.08659 | 2.08659 | 1.03703 |
| Night010 | 44 | 0.010000 | 0.87562 | 1.37053 | 2.02998 | 2.02998 | 1.03141 |
| Night010 | 45 | 0.010000 | 0.87612 | 1.39278 | 2.09747 | 2.09747 | 1.00344 |
| walking_halfsphere | 45 | 0.001000 | 0.86375 | 0.99025 | 0.98085 | 1.00000 | 0.96659 |

## Reproducibility and runtime

96 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 56 weighted Final calls and 96 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. The remote idle and ownership checks are retained with the delivery evidence.
