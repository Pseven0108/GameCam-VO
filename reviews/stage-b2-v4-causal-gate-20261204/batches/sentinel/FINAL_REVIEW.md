# Stage B2-v4 Sentinel

**PASS**. This phase has 10 new runs, 0 sealed reuses, and 20 frozen references. It passed 10/10 sentinel cases.

## Sentinel checks on final full trajectories

| Sequence | Seed | Support | Metric | Measured | Lower | Upper | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| downtown5 | 43 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.7212623 | — | 0.7400000 | PASS |
| downtown5 | 43 | PAIRWISE_INTERSECTION | sim3_ate_rmse | 0.2496940 | — | 0.2724750 | PASS |
| downtown5 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.7212623 | — | 0.7400000 | PASS |
| downtown5 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | sim3_ate_rmse | 0.2496940 | — | 0.2724750 | PASS |
| downtown7 | 43 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.6068541 | — | 0.6500000 | PASS |
| downtown7 | 43 | PAIRWISE_INTERSECTION | sim3_ate_rmse | 0.0532542 | — | 0.1680000 | PASS |
| downtown7 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.6068541 | — | 0.6500000 | PASS |
| downtown7 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | sim3_ate_rmse | 0.0532542 | — | 0.1680000 | PASS |
| downtown4 | 45 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.2813792 | — | 0.3175000 | PASS |
| downtown4 | 45 | PAIRWISE_INTERSECTION | sim3_ate_rmse | 0.2783791 | — | 0.3121040 | PASS |
| downtown4 | 45 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.2813792 | — | 0.3175000 | PASS |
| downtown4 | 45 | INTERSECTION_OF_ALL_THREE_METHODS | sim3_ate_rmse | 0.2783791 | — | 0.3121040 | PASS |
| downtown1 | 43 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.3823208 | — | 0.4500000 | PASS |
| downtown1 | 43 | PAIRWISE_INTERSECTION | sim3_ate_rmse | 0.1084116 | — | 0.1543000 | PASS |
| downtown1 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.3823208 | — | 0.4500000 | PASS |
| downtown1 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | sim3_ate_rmse | 0.1084116 | — | 0.1543000 | PASS |
| downtown2 | 43 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.5803962 | — | 0.5950000 | PASS |
| downtown2 | 43 | PAIRWISE_INTERSECTION | sim3_ate_rmse | 0.1899756 | — | 0.2510000 | PASS |
| downtown2 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.5803962 | — | 0.5950000 | PASS |
| downtown2 | 43 | INTERSECTION_OF_ALL_THREE_METHODS | sim3_ate_rmse | 0.1899756 | — | 0.2510000 | PASS |
| Night010 | 43 | INTERNAL | final_over_pre_median_ratio | 0.9938253 | 0.8500000 | 1.1500000 | PASS |
| Night010 | 44 | INTERNAL | final_over_pre_median_ratio | 0.9836646 | 0.8500000 | 1.1500000 | PASS |
| Night010 | 45 | INTERNAL | final_over_pre_median_ratio | 0.9106914 | 0.8500000 | 1.1500000 | PASS |
| bonn_balloon | 45 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.0278846 | — | 0.0282000 | PASS |
| bonn_balloon | 45 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.0278846 | — | 0.0282000 | PASS |
| walking_halfsphere | 45 | PAIRWISE_INTERSECTION | se3_ate_rmse | 0.0189223 | — | 0.0194600 | PASS |
| walking_halfsphere | 45 | INTERSECTION_OF_ALL_THREE_METHODS | se3_ate_rmse | 0.0189223 | — | 0.0194600 | PASS |

## Stage 2C checks

Phase 1 includes the applicable Stage 2C rows as diagnostics. Phase 2 and Phase 3 require their formal rows to pass.

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 10/10 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 10/10 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 7/7 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 7/7 | — |
| OWN_OUTPUT_SUPPORT | VIPER_internal_final_pre_anchor | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 10/10 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 10/10 | — |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 7/7 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 7/7 | — |
| PAIRWISE_INTERSECTION | VIPER_internal_final_pre_anchor | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 10/10 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 10/10 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 7/7 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 7/7 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_internal_final_pre_anchor | 3/3 | — |

## Causal agreement and effective gamma

The expected tau regimes are diagnostic. Online budgets use confirmed slots and Final Pass 1 includes every final keyframe.

| Sequence | Seed | Mean online tau | Final tau | Final rho | Final z90 | Online mean gamma | Final Pass 1 gamma | Final / pre |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 45 | 0.000000 | 0.000000 | 0.034645 | 3.112956 | 0.001131 | 0.001068 | 0.989066 |
| downtown1 | 43 | 1.000000 | 1.000000 | 0.028130 | 14.283577 | 0.014611 | 0.014411 | 0.994748 |
| downtown2 | 43 | 1.000000 | 1.000000 | 0.024024 | 18.823969 | 0.014790 | 0.014017 | 0.990254 |
| downtown4 | 45 | 0.995999 | 1.000000 | 0.021162 | 17.512506 | 0.014663 | 0.014107 | 0.982851 |
| downtown5 | 43 | 0.999925 | 1.000000 | 0.033324 | 22.121455 | 0.014853 | 0.014100 | 0.995036 |
| downtown7 | 43 | 0.016327 | 0.000000 | 0.069399 | 21.666348 | 0.010077 | 0.010000 | 0.961117 |
| Night010 | 43 | 1.000000 | 1.000000 | 0.035241 | 23.341863 | 0.014423 | 0.014283 | 0.993825 |
| Night010 | 44 | 1.000000 | 1.000000 | 0.032595 | 23.341863 | 0.014423 | 0.014284 | 0.983665 |
| Night010 | 45 | 1.000000 | 1.000000 | 0.032080 | 23.341863 | 0.014423 | 0.014276 | 0.910691 |
| walking_halfsphere | 45 | 0.000000 | 0.000000 | 0.070872 | 7.552895 | 0.001235 | 0.001210 | 0.969606 |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown5 | 43 | 0.751241 / 0.259539 | — | 0.721262 / 0.249694 |
| downtown7 | 43 | 0.725313 / 0.166663 | — | 0.606854 / 0.053254 |
| downtown4 | 45 | 0.317476 / 0.300115 | — | 0.281379 / 0.278379 |
| downtown1 | 43 | 0.484803 / 0.146704 | — | 0.382321 / 0.108412 |
| downtown2 | 43 | 0.595181 / 0.239085 | — | 0.580396 / 0.189976 |
| Night010 | 43 | 34.861374 / 20.920543 | — | 34.148842 / 28.044152 |
| Night010 | 44 | 35.028484 / 21.371371 | — | 33.787040 / 20.568153 |
| Night010 | 45 | 34.696617 / 14.225643 | — | 32.434853 / 21.509846 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.027885 / 0.026287 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | — | 0.018922 / 0.015543 |

## Reproducibility

120 Stage 2C metric rows reproduced with zero numeric difference. The phase was sealed before scoring. The GT-free runtime audit checks slot exclusion, cached gate updates, dampings, frozen dispatch and restoration against the received logs.
