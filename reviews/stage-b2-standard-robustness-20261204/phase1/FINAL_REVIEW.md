# Stage B1e · Consensus Gauge and GentleCap Final Pass 1

13 new runs and 13 evaluated candidate trajectories retain the B1d GentleCap frontend and frozen extensions. This review includes 143 frozen historical trajectories.

Pass 1 uses the unchanged continuous CleanStatic mask with GentleCap compensation. Downtown and VIPER retain gamma 0.010. The consensus guard selects the full CleanStatic median when the two estimated log scales differ by more than 0.05 with at least 64 valid pixels each. The 0.025 log deadzone governs whether the selected scale changes the map and translations.

**PASS for automatic B2 admission.** Stage 2C final-full checks passed 54/54. Bonn online and engineering audit results were PASS and PASS.

## Full trajectories on common support

Each cell gives SE3 ATE followed by Sim3 ATE. Real sequences use meters and VIPER uses game units.

| Sequence | M3D FocalFix | Stage 2C SafeP1 | B1d GentleCap | B1e Consensus |
| --- | --- | --- | --- | --- |
| downtown1 | 0.48480 / 0.14670 | 0.41971 / 0.11097 | 0.33732 / 0.12336 | 0.33752 / 0.12348 |
| downtown3 | 0.31505 / 0.13009 | 0.27619 / 0.13227 | 0.23741 / 0.13293 | 0.23718 / 0.13307 |
| bonn_crowd | 0.03055 / 0.01287 | 0.01536 / 0.01294 | 0.01598 / 0.01318 | 0.01565 / 0.01306 |
| walking_xyz | 0.02209 / 0.01216 | 0.01561 / 0.01217 | 0.01235 / 0.01224 | 0.01232 / 0.01223 |
| walking_halfsphere | 0.01979 / 0.01568 | 0.02715 / 0.01551 | 0.01932 / 0.01552 | 0.01858 / 0.01554 |
| downtown2 | 0.59518 / 0.23908 | 0.71521 / 0.19306 | 0.46655 / 0.17931 | 0.46709 / 0.17962 |
| downtown6 | 1.19999 / 0.53157 | 0.73634 / 0.38945 | 0.52389 / 0.35391 | 0.52258 / 0.35131 |
| downtown7 | 0.72531 / 0.16666 | 0.81508 / 0.05395 | 0.56203 / 0.05319 | 0.55503 / 0.05317 |
| sitting_static | 0.01295 / 0.00477 | 0.00488 / 0.00477 | 0.00488 / 0.00477 | 0.00486 / 0.00476 |
| Day004 | 1.67965 / 0.59222 | 0.50017 / 0.34339 | 0.65384 / 0.37918 | 0.65683 / 0.37851 |
| Night010 | 34.86137 / 20.92054 | 34.60598 / 28.58726 | 35.01796 / 32.18994 | 34.50381 / 21.42882 |
| Rain031 | 4.36938 / 1.22536 | 2.40958 / 1.09578 | 2.58068 / 1.62264 | 2.52180 / 1.61741 |
| Snow034 | 2.90317 / 0.02302 | 2.11949 / 0.02080 | 2.45213 / 0.02098 | 2.45088 / 0.02091 |

## Bonn online checks

Admission uses the candidate-parent timestamp intersection. Own and all-method common support results are retained.

| Metric | Support | SE3 or Sim3 ATE | Parent | Ratio | Pass |
| --- | --- | --- | --- | --- | --- |
| se3_ate_rmse | OWN_OUTPUT_SUPPORT | 0.02381 | 0.02357 | 1.00987 | PASS |
| se3_ate_rmse | PAIRWISE_INTERSECTION | 0.02381 | 0.02357 | 1.00987 | PASS |
| se3_ate_rmse | INTERSECTION_OF_ALL_TWELVE_METHODS | 0.02381 | 0.02357 | 1.00987 | PASS |
| sim3_ate_rmse | OWN_OUTPUT_SUPPORT | 0.01812 | 0.01726 | 1.04981 | PASS |
| sim3_ate_rmse | PAIRWISE_INTERSECTION | 0.01812 | 0.01726 | 1.04981 | PASS |
| sim3_ate_rmse | INTERSECTION_OF_ALL_TWELVE_METHODS | 0.01812 | 0.01726 | 1.04981 | PASS |

## Gauge and Pass 1

| Sequence | Pass 1 gamma | Top25 s | CleanStatic s | Used estimate | Applied s | Final / pre disparity |
| --- | --- | --- | --- | --- | --- | --- |
| bonn_crowd | 0.001174 | 0.89177 | 0.88940 | top25 | 0.89177 | 0.99093 |
| downtown1 | 0.010000 | 1.00205 | 0.99882 | top25 | 1.00000 | 0.99937 |
| downtown2 | 0.010000 | 0.99889 | 0.99498 | top25 | 1.00000 | 0.99711 |
| downtown3 | 0.010000 | 0.99974 | 0.99789 | top25 | 1.00000 | 0.99957 |
| downtown6 | 0.010000 | 1.03941 | 1.02021 | top25 | 1.03941 | 0.94793 |
| downtown7 | 0.010000 | 0.98528 | 0.98179 | top25 | 1.00000 | 0.96746 |
| sitting_static | 0.001158 | 1.28475 | 1.28009 | top25 | 1.28475 | 0.98713 |
| Day004 | 0.010000 | 1.07364 | 1.05781 | top25 | 1.07364 | 0.95605 |
| Night010 | 0.010000 | 0.45802 | 0.87308 | clean_static_consensus_fallback | 0.87308 | 1.02584 |
| Rain031 | 0.010000 | 1.18393 | 1.19770 | top25 | 1.18393 | 1.01283 |
| Snow034 | 0.010000 | 1.01838 | 1.01275 | top25 | 1.00000 | 0.96717 |
| walking_halfsphere | 0.001345 | 0.99207 | 0.98870 | top25 | 1.00000 | 0.97095 |
| walking_xyz | 0.001341 | 0.99710 | 0.99502 | top25 | 1.00000 | 0.98715 |

## All 54 seed-43 Stage 2C final-full checks

The single-seed checks use nine real sequences and four VIPER windows. The mean checks are evaluated at seed 43 as a proxy.

| Sequence | Check | Value | Limit | Result |
| --- | --- | --- | --- | --- |
| downtown1 | Real SE3 mean proxy | 0.69620 | 1.0 | PASS |
| downtown1 | Real SE3 seed pair | 0.69620 | 1.05 | PASS |
| downtown1 | Real Sim3 mean proxy | 0.84169 | 1.05 | PASS |
| downtown1 | Real Sim3 seed pair | 0.84169 | 1.1 | PASS |
| downtown1 | Real SE3 absolute cap | 0.33752 | 0.45 | PASS |
| downtown1 | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| downtown3 | Real SE3 mean proxy | 0.75284 | 1.0 | PASS |
| downtown3 | Real SE3 seed pair | 0.75284 | 1.05 | PASS |
| downtown3 | Real Sim3 mean proxy | 1.02298 | 1.05 | PASS |
| downtown3 | Real Sim3 seed pair | 1.02298 | 1.1 | PASS |
| downtown3 | Real SE3 absolute cap | 0.23718 | 0.32 | PASS |
| downtown3 | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| bonn_crowd | Real SE3 mean proxy | 0.51240 | 1.0 | PASS |
| bonn_crowd | Real SE3 seed pair | 0.51240 | 1.05 | PASS |
| bonn_crowd | Real Sim3 mean proxy | 1.01521 | 1.05 | PASS |
| bonn_crowd | Real Sim3 seed pair | 1.01521 | 1.1 | PASS |
| bonn_crowd | Real SE3 absolute cap | 0.01565 | 0.024 | PASS |
| bonn_crowd | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| walking_xyz | Real SE3 mean proxy | 0.55751 | 1.0 | PASS |
| walking_xyz | Real SE3 seed pair | 0.55751 | 1.05 | PASS |
| walking_xyz | Real Sim3 mean proxy | 1.00520 | 1.05 | PASS |
| walking_xyz | Real Sim3 seed pair | 1.00520 | 1.1 | PASS |
| walking_xyz | Real SE3 absolute cap | 0.01232 | 0.024 | PASS |
| walking_xyz | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| walking_halfsphere | Real SE3 mean proxy | 0.93885 | 1.0 | PASS |
| walking_halfsphere | Real SE3 seed pair | 0.93885 | 1.05 | PASS |
| walking_halfsphere | Real Sim3 mean proxy | 0.99084 | 1.05 | PASS |
| walking_halfsphere | Real Sim3 seed pair | 0.99084 | 1.1 | PASS |
| walking_halfsphere | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| downtown2 | Real SE3 mean proxy | 0.78478 | 1.0 | PASS |
| downtown2 | Real SE3 seed pair | 0.78478 | 1.05 | PASS |
| downtown2 | Real Sim3 mean proxy | 0.75128 | 1.05 | PASS |
| downtown2 | Real Sim3 seed pair | 0.75128 | 1.1 | PASS |
| downtown2 | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| downtown6 | Real SE3 mean proxy | 0.43548 | 1.0 | PASS |
| downtown6 | Real SE3 seed pair | 0.43548 | 1.05 | PASS |
| downtown6 | Real Sim3 mean proxy | 0.66089 | 1.05 | PASS |
| downtown6 | Real Sim3 seed pair | 0.66089 | 1.1 | PASS |
| downtown6 | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| downtown7 | Real SE3 mean proxy | 0.76523 | 1.0 | PASS |
| downtown7 | Real SE3 seed pair | 0.76523 | 1.05 | PASS |
| downtown7 | Real Sim3 mean proxy | 0.31906 | 1.05 | PASS |
| downtown7 | Real Sim3 seed pair | 0.31906 | 1.1 | PASS |
| downtown7 | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| sitting_static | Real SE3 mean proxy | 0.37516 | 1.0 | PASS |
| sitting_static | Real SE3 seed pair | 0.37516 | 1.05 | PASS |
| sitting_static | Real Sim3 mean proxy | 0.99765 | 1.05 | PASS |
| sitting_static | Real Sim3 seed pair | 0.99765 | 1.1 | PASS |
| sitting_static | Complete coverage and runtime contract | 1.00000 | [1.0, 1.0] | PASS |
| Day004 | VIPER SE3 seed pair | 0.39105 | 1.05 | PASS |
| Night010 | VIPER internal disparity | 1.02584 | [0.85, 1.15] | PASS |
| Rain031 | VIPER SE3 seed pair | 0.57715 | 1.05 | PASS |
| Snow034 | VIPER internal disparity | 0.96717 | [0.85, 1.15] | PASS |
| Snow034 | VIPER SE3 seed pair | 0.84421 | 1.05 | PASS |

## Reproducibility and runtime

858 frozen history metrics were independently reproduced with zero numeric difference. The candidate runs made 91 weighted Final calls and 156 native Final calls. All raw metrics, supports, RPE, coverage and audit evidence are available in scoring.

The completed matrix was SHA256 sealed and independently verified before scoring. POWER_POLICY_FINAL_CHECK.json records the remote idle state under KEEP_REMOTE_ONLINE.
