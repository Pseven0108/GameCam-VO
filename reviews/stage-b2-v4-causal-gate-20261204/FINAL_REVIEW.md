# Stage B2-v4 causal geometric-agreement gate

**STOPPED_AT_CONFIRMATION** with 20 formal runs and one standalone GPU contract. The last reached phase recorded FAIL.

## Completed phases

| Phase | New runs | Reused | Cumulative | Decision | Reference rows reproduced |
| --- | --- | --- | --- | --- | --- |
| sentinel | 10 | 0 | 10 | PASS | 120 |
| confirmation | 10 | 10 | 20 | FAIL | 240 |

## Contract and runtime scope

The candidate uses the confirmed slots for online agreement and budget statistics. Final Pass 1 uses every final keyframe. The frozen CUDA kernels and Consensus gauge retain their audited dispatch. The two endpoint caps passed on isolated clones of real BA inputs.

Expected tau regimes are recorded for diagnosis. All promotion decisions use the preregistered numeric gates and engineering checks. The remote RTX 3090 follows KEEP_REMOTE_ONLINE.


## Sentinel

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


## Confirmation

**FAIL**. This phase has 10 new runs, 10 sealed reuses, and 40 frozen references. It passed 10/10 sentinel cases.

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
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 18/18 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 18/18 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 4/5 | bonn_balloon/mean |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 15/15 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 5/5 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 15/15 | — |
| OWN_OUTPUT_SUPPORT | VIPER_internal_final_pre_anchor | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 18/18 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 18/18 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 4/5 | bonn_balloon/mean |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 15/15 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 5/5 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 15/15 | — |
| PAIRWISE_INTERSECTION | VIPER_internal_final_pre_anchor | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 18/18 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 18/18 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 4/5 | bonn_balloon/mean |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 15/15 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 5/5 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 15/15 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_internal_final_pre_anchor | 3/3 | — |

## Causal agreement and effective gamma

The expected tau regimes are diagnostic. Online budgets use confirmed slots and Final Pass 1 includes every final keyframe.

| Sequence | Seed | Mean online tau | Final tau | Final rho | Final z90 | Online mean gamma | Final Pass 1 gamma | Final / pre |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.000000 | 0.000000 | 0.035058 | 3.112956 | 0.001131 | 0.001066 | 0.993428 |
| bonn_balloon | 44 | 0.000000 | 0.000000 | 0.034431 | 3.112956 | 0.001131 | 0.001067 | 0.984762 |
| downtown4 | 43 | 0.995999 | 1.000000 | 0.021104 | 17.512506 | 0.014663 | 0.014105 | 0.982672 |
| downtown4 | 44 | 0.995999 | 1.000000 | 0.021354 | 17.512506 | 0.014663 | 0.014108 | 0.982631 |
| downtown5 | 44 | 0.999935 | 1.000000 | 0.033291 | 22.121455 | 0.014853 | 0.014100 | 0.995136 |
| downtown5 | 45 | 0.999959 | 1.000000 | 0.033377 | 22.121455 | 0.014853 | 0.014100 | 0.995145 |
| downtown7 | 44 | 0.016351 | 0.000000 | 0.069240 | 21.666348 | 0.010077 | 0.010000 | 0.960226 |
| downtown7 | 45 | 0.016289 | 0.000000 | 0.069132 | 21.666348 | 0.010077 | 0.010000 | 0.960757 |
| walking_halfsphere | 43 | 0.000033 | 0.000000 | 0.070631 | 7.552895 | 0.001235 | 0.001210 | 0.970033 |
| walking_halfsphere | 44 | 0.000000 | 0.000000 | 0.071229 | 7.552895 | 0.001235 | 0.001211 | 0.969771 |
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
| downtown5 | 44 | 0.749387 / 0.259404 | — | 0.720859 / 0.249519 |
| downtown5 | 45 | 0.751281 / 0.259701 | — | 0.722645 / 0.249893 |
| downtown7 | 44 | 0.711502 / 0.161492 | — | 0.599600 / 0.053102 |
| downtown7 | 45 | 0.732894 / 0.175382 | — | 0.603200 / 0.053078 |
| downtown4 | 43 | 0.321029 / 0.306775 | — | 0.279624 / 0.277413 |
| downtown4 | 44 | 0.319670 / 0.302629 | — | 0.277572 / 0.275318 |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.028223 / 0.026234 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.027284 / 0.026106 |
| walking_halfsphere | 43 | 0.019794 / 0.015680 | — | 0.019208 / 0.015543 |
| walking_halfsphere | 44 | 0.020148 / 0.015614 | — | 0.018913 / 0.015564 |

## Reproducibility

240 Stage 2C metric rows reproduced with zero numeric difference. The phase was sealed before scoring. The GT-free runtime audit checks slot exclusion, cached gate updates, dampings, frozen dispatch and restoration against the received logs.
