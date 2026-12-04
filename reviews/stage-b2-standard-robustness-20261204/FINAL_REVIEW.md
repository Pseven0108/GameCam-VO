# Stage B2 · Consensus Gauge and GentleCap Final Pass 1

35 new runs and 48 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 96 frozen historical trajectories.

Pass 1 uses the unchanged continuous CleanStatic mask with GentleCap compensation. Downtown and VIPER retain gamma 0.010. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**FAIL against the standard Stage 2C criteria.** B2 evaluates 12 real sequences and four VIPER windows at seeds 43, 44 and 45.

## Final full SE3 and Sim3

Each cell gives mean ± sample SD on three-method common support. Real errors use meters and VIPER errors use game units.

| Sequence | Metric | M3D FocalFix | Stage 2C SafeP1 | B1e Consensus |
| --- | --- | --- | --- | --- |
| downtown1 | SE3 | 0.48430 ± 0.00066 | 0.41911 ± 0.00086 | 0.33762 ± 0.00057 |
| downtown1 | Sim3 | 0.14784 ± 0.00132 | 0.11142 ± 0.00117 | 0.12351 ± 0.00061 |
| downtown3 | SE3 | 0.31951 ± 0.00406 | 0.27377 ± 0.00412 | 0.23892 ± 0.00156 |
| downtown3 | Sim3 | 0.12913 ± 0.00115 | 0.13121 ± 0.00179 | 0.13348 ± 0.00043 |
| bonn_crowd | SE3 | 0.03159 ± 0.00186 | 0.01565 ± 0.00026 | 0.01578 ± 0.00026 |
| bonn_crowd | Sim3 | 0.01307 ± 0.00018 | 0.01312 ± 0.00019 | 0.01316 ± 0.00016 |
| walking_xyz | SE3 | 0.02135 ± 0.00306 | 0.01557 ± 0.00009 | 0.01237 ± 0.00005 |
| walking_xyz | Sim3 | 0.01215 ± 0.00002 | 0.01212 ± 0.00005 | 0.01223 ± 0.00001 |
| Day004 | SE3 | 1.67981 ± 0.11310 | 0.47108 ± 0.10878 | 0.62634 ± 0.11627 |
| Day004 | Sim3 | 0.59249 ± 0.06255 | 0.33381 ± 0.04697 | 0.36914 ± 0.05914 |
| Night010 | SE3 | 34.86216 ± 0.16594 | 34.19271 ± 0.44383 | 34.51971 ± 0.12480 |
| Night010 | Sim3 | 18.83919 ± 4.00180 | 22.06790 ± 6.30872 | 20.07019 ± 2.31322 |
| Rain031 | SE3 | 4.37024 ± 0.23601 | 2.07209 ± 0.37000 | 2.31672 ± 0.29326 |
| Rain031 | Sim3 | 1.23714 ± 0.08014 | 1.15264 ± 0.06142 | 1.49603 ± 0.15608 |
| Snow034 | SE3 | 2.52042 ± 0.33370 | 1.77756 ± 0.30190 | 2.03420 ± 0.36885 |
| Snow034 | Sim3 | 0.02443 ± 0.00271 | 0.02426 ± 0.00315 | 0.02352 ± 0.00345 |
| bonn_balloon | SE3 | 0.02773 ± 0.00055 | 0.02753 ± 0.00008 | 0.02771 ± 0.00081 |
| bonn_balloon | Sim3 | 0.02647 ± 0.00004 | 0.02606 ± 0.00014 | 0.02612 ± 0.00010 |
| sitting_static | SE3 | 0.01294 ± 0.00021 | 0.00488 ± 0.00000 | 0.00487 ± 0.00001 |
| sitting_static | Sim3 | 0.00477 ± 0.00000 | 0.00476 ± 0.00000 | 0.00477 ± 0.00001 |
| walking_halfsphere | SE3 | 0.01980 ± 0.00035 | 0.02702 ± 0.00016 | 0.01863 ± 0.00025 |
| walking_halfsphere | Sim3 | 0.01567 ± 0.00005 | 0.01550 ± 0.00002 | 0.01555 ± 0.00006 |
| downtown2 | SE3 | 0.59683 ± 0.00149 | 0.71207 ± 0.00274 | 0.46611 ± 0.00092 |
| downtown2 | Sim3 | 0.24006 ± 0.00107 | 0.19294 ± 0.00018 | 0.17829 ± 0.00118 |
| downtown4 | SE3 | 0.31939 ± 0.00179 | 0.24848 ± 0.00189 | 0.32012 ± 0.00161 |
| downtown4 | Sim3 | 0.30317 ± 0.00336 | 0.23770 ± 0.00138 | 0.31873 ± 0.00134 |
| downtown5 | SE3 | 0.75064 ± 0.00108 | 0.64951 ± 0.00183 | 1.06889 ± 0.00102 |
| downtown5 | Sim3 | 0.25955 ± 0.00015 | 0.23892 ± 0.00111 | 0.24912 ± 0.00003 |
| downtown6 | SE3 | 1.19409 ± 0.01055 | 0.73444 ± 0.00220 | 0.51938 ± 0.00285 |
| downtown6 | Sim3 | 0.52856 ± 0.00330 | 0.37987 ± 0.00864 | 0.34479 ± 0.00637 |
| downtown7 | SE3 | 0.72324 ± 0.01085 | 0.81796 ± 0.00478 | 0.55717 ± 0.00187 |
| downtown7 | Sim3 | 0.16785 ± 0.00702 | 0.05322 ± 0.00063 | 0.05327 ± 0.00008 |

## Stage 2C gate results

| Support | Check | Passed | Status | Failed items |
| --- | --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Real_complete_finite_100pct_prediction_coverage | 36/36 | PASS |  |
| OWN_OUTPUT_SUPPORT | Real_hardware_and_dispatch_audit | 36/36 | PASS |  |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_nonregression | 10/12 | FAIL | downtown4, downtown5 |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_max_5pct_regression | 33/36 | FAIL | downtown5/s43, downtown5/s44, downtown5/s45 |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_max_5pct_regression | 11/12 | FAIL | downtown4 |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_max_10pct_regression | 36/36 | PASS |  |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_mean_absolute_caps | 4/4 | PASS |  |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_worst_seed_absolute_caps | 4/4 | PASS |  |
| OWN_OUTPUT_SUPPORT | VIPER_Night_Snow_internal_final_pre_anchor | 5/6 | FAIL | train_010_00245-00308/s44 |
| OWN_OUTPUT_SUPPORT | VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression | 3/3 | PASS |  |
| OWN_OUTPUT_SUPPORT | VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression | 9/9 | PASS |  |
| PAIRWISE_INTERSECTION | Real_complete_finite_100pct_prediction_coverage | 36/36 | PASS |  |
| PAIRWISE_INTERSECTION | Real_hardware_and_dispatch_audit | 36/36 | PASS |  |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_nonregression | 10/12 | FAIL | downtown4, downtown5 |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_max_5pct_regression | 33/36 | FAIL | downtown5/s43, downtown5/s44, downtown5/s45 |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_max_5pct_regression | 11/12 | FAIL | downtown4 |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_max_10pct_regression | 36/36 | PASS |  |
| PAIRWISE_INTERSECTION | Canary_real_SE3_mean_absolute_caps | 4/4 | PASS |  |
| PAIRWISE_INTERSECTION | Canary_real_SE3_worst_seed_absolute_caps | 4/4 | PASS |  |
| PAIRWISE_INTERSECTION | VIPER_Night_Snow_internal_final_pre_anchor | 5/6 | FAIL | train_010_00245-00308/s44 |
| PAIRWISE_INTERSECTION | VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression | 3/3 | PASS |  |
| PAIRWISE_INTERSECTION | VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression | 9/9 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_complete_finite_100pct_prediction_coverage | 36/36 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_hardware_and_dispatch_audit | 36/36 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_nonregression | 10/12 | FAIL | downtown4, downtown5 |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_max_5pct_regression | 33/36 | FAIL | downtown5/s43, downtown5/s44, downtown5/s45 |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_max_5pct_regression | 11/12 | FAIL | downtown4 |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_max_10pct_regression | 36/36 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_mean_absolute_caps | 4/4 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_worst_seed_absolute_caps | 4/4 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_Night_Snow_internal_final_pre_anchor | 5/6 | FAIL | train_010_00245-00308/s44 |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_Day_Rain_Snow_SE3_mean_max_5pct_regression | 3/3 | PASS |  |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_Day_Rain_Snow_SE3_pair_max_5pct_regression | 9/9 | PASS |  |

## Comparison with Stage 2C SafeP1

| Sequence | Metric | Consensus | SafeP1 | Ratio |
| --- | --- | --- | --- | --- |
| downtown1 | se3_ate_rmse | 0.33762 | 0.41911 | 0.80556 |
| downtown1 | sim3_ate_rmse | 0.12351 | 0.11142 | 1.10853 |
| downtown3 | se3_ate_rmse | 0.23892 | 0.27377 | 0.87269 |
| downtown3 | sim3_ate_rmse | 0.13348 | 0.13121 | 1.01731 |
| bonn_crowd | se3_ate_rmse | 0.01578 | 0.01565 | 1.00883 |
| bonn_crowd | sim3_ate_rmse | 0.01316 | 0.01312 | 1.00343 |
| walking_xyz | se3_ate_rmse | 0.01237 | 0.01557 | 0.79453 |
| walking_xyz | sim3_ate_rmse | 0.01223 | 0.01212 | 1.00916 |
| Day004 | se3_ate_rmse | 0.62634 | 0.47108 | 1.32960 |
| Day004 | sim3_ate_rmse | 0.36914 | 0.33381 | 1.10584 |
| Night010 | se3_ate_rmse | 34.51971 | 34.19271 | 1.00956 |
| Night010 | sim3_ate_rmse | 20.07019 | 22.06790 | 0.90947 |
| Rain031 | se3_ate_rmse | 2.31672 | 2.07209 | 1.11806 |
| Rain031 | sim3_ate_rmse | 1.49603 | 1.15264 | 1.29791 |
| Snow034 | se3_ate_rmse | 2.03420 | 1.77756 | 1.14438 |
| Snow034 | sim3_ate_rmse | 0.02352 | 0.02426 | 0.96941 |
| bonn_balloon | se3_ate_rmse | 0.02771 | 0.02753 | 1.00658 |
| bonn_balloon | sim3_ate_rmse | 0.02612 | 0.02606 | 1.00222 |
| sitting_static | se3_ate_rmse | 0.00487 | 0.00488 | 0.99780 |
| sitting_static | sim3_ate_rmse | 0.00477 | 0.00476 | 1.00037 |
| walking_halfsphere | se3_ate_rmse | 0.01863 | 0.02702 | 0.68966 |
| walking_halfsphere | sim3_ate_rmse | 0.01555 | 0.01550 | 1.00360 |
| downtown2 | se3_ate_rmse | 0.46611 | 0.71207 | 0.65459 |
| downtown2 | sim3_ate_rmse | 0.17829 | 0.19294 | 0.92408 |
| downtown4 | se3_ate_rmse | 0.32012 | 0.24848 | 1.28833 |
| downtown4 | sim3_ate_rmse | 0.31873 | 0.23770 | 1.34093 |
| downtown5 | se3_ate_rmse | 1.06889 | 0.64951 | 1.64569 |
| downtown5 | sim3_ate_rmse | 0.24912 | 0.23892 | 1.04270 |
| downtown6 | se3_ate_rmse | 0.51938 | 0.73444 | 0.70718 |
| downtown6 | sim3_ate_rmse | 0.34479 | 0.37987 | 0.90766 |
| downtown7 | se3_ate_rmse | 0.55717 | 0.81796 | 0.68118 |
| downtown7 | sim3_ate_rmse | 0.05327 | 0.05322 | 1.00084 |

## Reproducibility and runtime

576 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 336 weighted Final calls and 576 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. POWER_POLICY_FINAL_CHECK.json records the remote idle state under KEEP_REMOTE_ONLINE.
