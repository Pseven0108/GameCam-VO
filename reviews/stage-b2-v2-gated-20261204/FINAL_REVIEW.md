# Stage B2-v2 · Gated depth-prior evaluation

**Both candidate arms missed the preregistered sentinel gate. Execution stopped after Phase 1b.** The pipeline completed 14 new scored runs and one standalone GPU contract probe.

The trial replaces the range statistic with the valid-depth median. The primary arm uses a 1.5× median multiplier and a 0.35 range floor. The contingent arm uses 2.0× and 0.45. Both retain the byte-identical Stage B2 Final BA adapter.

## Completed batches

| Batch | New runs | Candidate cases | Decision | Historical score rows reproduced |
| --- | --- | --- | --- | --- |
| a_sentinel | 7 | 7 | FAIL | 84 |
| b_sentinel | 7 | 7 | FAIL | 84 |

## Sentinel measurements

The numeric thresholds are fixed and zero margin fails the screen. The Downtown4 Sim3 limit uses the exact stated product, 0.312104.

| Arm | Sequence | Seed | Measure | Value | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| a_sentinel | downtown5 | 43 | se3_ate_rmse | 0.9661718 | — | 0.7512 | FAIL |
| a_sentinel | downtown5 | 43 | sim3_ate_rmse | 0.2444223 | — | 0.272475 | PASS |
| a_sentinel | downtown4 | 45 | se3_ate_rmse | 0.2799865 | — | 0.3175 | PASS |
| a_sentinel | downtown4 | 45 | sim3_ate_rmse | 0.2772997 | — | 0.312104 | PASS |
| a_sentinel | Night010 | 43 | final_over_pre_median_ratio | 1.0913088 | 0.85 | 1.15 | PASS |
| a_sentinel | Night010 | 44 | final_over_pre_median_ratio | 1.0647198 | 0.85 | 1.15 | PASS |
| a_sentinel | Night010 | 45 | final_over_pre_median_ratio | 1.0436317 | 0.85 | 1.15 | PASS |
| a_sentinel | bonn_balloon | 45 | se3_ate_rmse | 0.0281477 | — | 0.0282 | PASS |
| a_sentinel | walking_halfsphere | 45 | se3_ate_rmse | 0.0189628 | — | 0.01946 | PASS |
| b_sentinel | downtown5 | 43 | se3_ate_rmse | 0.9366425 | — | 0.7512 | FAIL |
| b_sentinel | downtown5 | 43 | sim3_ate_rmse | 0.2453397 | — | 0.272475 | PASS |
| b_sentinel | downtown4 | 45 | se3_ate_rmse | 0.2744702 | — | 0.3175 | PASS |
| b_sentinel | downtown4 | 45 | sim3_ate_rmse | 0.2712721 | — | 0.312104 | PASS |
| b_sentinel | Night010 | 43 | final_over_pre_median_ratio | 1.0564601 | 0.85 | 1.15 | PASS |
| b_sentinel | Night010 | 44 | final_over_pre_median_ratio | 1.0136747 | 0.85 | 1.15 | PASS |
| b_sentinel | Night010 | 45 | final_over_pre_median_ratio | 1.0817657 | 0.85 | 1.15 | PASS |
| b_sentinel | bonn_balloon | 45 | se3_ate_rmse | 0.0278873 | — | 0.0282 | PASS |
| b_sentinel | walking_halfsphere | 45 | se3_ate_rmse | 0.0191353 | — | 0.01946 | PASS |

## Execution and review evidence

Each batch was scored only after complete output sealing and rehashing. Historical Stage 2C scores for the admitted cases were independently reproduced without numeric differences. The ZIP contains exact gates, all scored support sets, RPE, Final BA telemetry and the frozen artifact hashes. The remote instance was left online with an idle GPU.

## Batch a_sentinel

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


## Batch b_sentinel

7 new runs and 7 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 14 frozen historical trajectories.

This arm uses the valid depth median Q50, range multiplier 2.0 and weight floor 0.45. Pass 1 retains the continuous CleanStatic mask and GentleCap compensation. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**FAIL** · 6/7 sentinel runs and 8/9 numeric checks passed.

Zero margin fails the sentinel screen. The Downtown4 Sim3 upper bound is the exact product 1.04 × 0.3001.

## Sentinel checks

| Sequence | Seed | Measure | Value | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- |
| downtown5 | 43 | se3_ate_rmse | 0.9366425 | — | 0.7512 | FAIL |
| downtown5 | 43 | sim3_ate_rmse | 0.2453397 | — | 0.272475 | PASS |
| downtown4 | 45 | se3_ate_rmse | 0.2744702 | — | 0.3175 | PASS |
| downtown4 | 45 | sim3_ate_rmse | 0.2712721 | — | 0.312104 | PASS |
| Night010 | 43 | final_over_pre_median_ratio | 1.0564601 | 0.85 | 1.15 | PASS |
| Night010 | 44 | final_over_pre_median_ratio | 1.0136747 | 0.85 | 1.15 | PASS |
| Night010 | 45 | final_over_pre_median_ratio | 1.0817657 | 0.85 | 1.15 | PASS |
| bonn_balloon | 45 | se3_ate_rmse | 0.0278873 | — | 0.0282 | PASS |
| walking_halfsphere | 45 | se3_ate_rmse | 0.0191353 | — | 0.01946 | PASS |

## Full trajectory comparison

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown5 | 43 | 0.751241 / 0.259539 | 0.647402 / 0.239268 | 0.936642 / 0.245340 |
| downtown4 | 45 | 0.317476 / 0.300115 | 0.249076 / 0.237660 | 0.274470 / 0.271272 |
| Night010 | 43 | 34.861374 / 20.920543 | 34.605978 / 28.587256 | 34.981620 / 34.507871 |
| Night010 | 44 | 35.028484 / 21.371371 | 34.248549 / 21.623061 | 34.307256 / 30.720605 |
| Night010 | 45 | 34.696617 / 14.225643 | 33.723605 / 15.993372 | 34.367948 / 29.303758 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | 0.027520 / 0.026061 | 0.027887 / 0.025986 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | 0.026831 / 0.015470 | 0.019135 / 0.015555 |

## Final BA diagnostics

| Sequence | Seed | Pass 1 gamma | Pass 1 mean strength | Top25 estimate | CleanStatic estimate | Applied scale | Final / pre disparity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 45 | 0.001068 | 0.46817 | 1.00226 | 1.00021 | 1.00000 | 0.99084 |
| downtown4 | 45 | 0.010000 | 0.44927 | 0.99959 | 0.99739 | 1.00000 | 0.99389 |
| downtown5 | 43 | 0.010000 | 0.46177 | 1.00086 | 0.99821 | 1.00000 | 0.99932 |
| Night010 | 43 | 0.010000 | 0.41160 | 1.12482 | 1.50683 | 1.50683 | 1.05646 |
| Night010 | 44 | 0.010000 | 0.41165 | 1.59901 | 2.43417 | 2.43417 | 1.01367 |
| Night010 | 45 | 0.010000 | 0.41169 | 1.64240 | 2.49390 | 2.49390 | 1.08177 |
| walking_halfsphere | 45 | 0.001210 | 0.41313 | 0.99220 | 0.98803 | 1.00000 | 0.97031 |

## Reproducibility and runtime

84 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 49 weighted Final calls and 84 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. The remote idle and ownership checks are retained with the delivery evidence.

