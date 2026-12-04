# Stage B2-v7 confirmation

**PASS**. 9 new trajectories and 14 sealed reuses. 11 candidate trajectories reuse authenticated zero-ULP B2-v4 runs.

## Stage 2C gate values

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 20/20 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 20/20 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 6/6 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 20/20 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 6/6 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 20/20 | — |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_mean_absolute_cap | 1/1 | — |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_worst_seed_absolute_cap | 1/1 | — |
| OWN_OUTPUT_SUPPORT | VIPER_internal_final_pre_anchor | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 20/20 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 20/20 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 6/6 | — |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 20/20 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 6/6 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 20/20 | — |
| PAIRWISE_INTERSECTION | Canary_real_SE3_mean_absolute_cap | 1/1 | — |
| PAIRWISE_INTERSECTION | Canary_real_SE3_worst_seed_absolute_cap | 1/1 | — |
| PAIRWISE_INTERSECTION | VIPER_internal_final_pre_anchor | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 20/20 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 20/20 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 6/6 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 20/20 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 6/6 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 20/20 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_mean_absolute_cap | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_worst_seed_absolute_cap | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_internal_final_pre_anchor | 3/3 | — |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.027397 / 0.026197 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.027317 / 0.026137 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.027434 / 0.026189 |
| downtown1 | 43 | 0.484803 / 0.146704 | — | 0.382321 / 0.108412 |
| downtown2 | 43 | 0.595181 / 0.239085 | — | 0.580396 / 0.189976 |
| downtown5 | 43 | 0.751241 / 0.259539 | — | 0.721262 / 0.249694 |
| downtown5 | 44 | 0.749387 / 0.259404 | — | 0.720859 / 0.249519 |
| downtown5 | 45 | 0.751281 / 0.259701 | — | 0.722645 / 0.249893 |
| downtown7 | 43 | 0.725313 / 0.166663 | — | 0.606854 / 0.053254 |
| downtown7 | 44 | 0.711502 / 0.161492 | — | 0.599600 / 0.053102 |
| downtown7 | 45 | 0.732894 / 0.175382 | — | 0.603200 / 0.053078 |
| Night010 | 43 | 34.861374 / 20.920543 | — | 34.148842 / 28.044152 |
| Night010 | 44 | 35.028484 / 21.371371 | — | 33.787040 / 20.568153 |
| Night010 | 45 | 34.696617 / 14.225643 | — | 32.434853 / 21.509846 |
| bonn_crowd | 43 | 0.030549 / 0.012865 | — | 0.015817 / 0.013146 |
| bonn_crowd | 44 | 0.030490 / 0.013157 | — | 0.015628 / 0.013143 |
| bonn_crowd | 45 | 0.033733 / 0.013201 | — | 0.016210 / 0.013377 |
| walking_halfsphere | 43 | 0.019794 / 0.015680 | — | 0.019709 / 0.015536 |
| walking_halfsphere | 44 | 0.020148 / 0.015614 | — | 0.017896 / 0.015543 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | — | 0.019474 / 0.015586 |
| downtown4 | 43 | 0.321029 / 0.306775 | — | 0.280352 / 0.278265 |
| downtown4 | 44 | 0.319670 / 0.302629 | — | 0.278754 / 0.276449 |
| downtown4 | 45 | 0.317476 / 0.300115 | — | 0.289403 / 0.286618 |

## Simplex and budget telemetry

| Sequence | Seed | Mean online tau | Final tau | Final conflict | Final short | Final long | Final Pass 1 gamma | Gauge log deadzone | Applied gauge scale |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_crowd | 43 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 0.881099 |
| bonn_crowd | 44 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 0.914533 |
| bonn_crowd | 45 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 0.864633 |
| downtown4 | 43 | 0.995999 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014105 | 0.025000 | 1.000000 |
| downtown4 | 44 | 0.995999 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014107 | 0.025000 | 1.000000 |
| downtown4 | 45 | 0.995999 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014107 | 0.025000 | 1.000000 |
| walking_halfsphere | 43 | 0.000051 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001210 | 0.025000 | 1.000000 |
| walking_halfsphere | 44 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001211 | 0.025000 | 1.000000 |
| walking_halfsphere | 45 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001210 | 0.025000 | 1.000000 |
| bonn_balloon | 43 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 1.001974 |
| bonn_balloon | 44 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 1.004923 |
| bonn_balloon | 45 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 0.998965 |
| downtown5 | 44 | 0.999935 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014100 | 0.025000 | 1.000000 |
| downtown5 | 45 | 0.999959 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014100 | 0.025000 | 1.000000 |
| downtown7 | 44 | 0.016351 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| downtown7 | 45 | 0.016289 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| downtown1 | 43 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014411 | 0.025000 | 1.000000 |
| downtown2 | 43 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014017 | 0.025000 | 1.000000 |
| downtown5 | 43 | 0.999925 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014100 | 0.025000 | 1.000000 |
| downtown7 | 43 | 0.016327 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| Night010 | 43 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014283 | 0.025000 | 2.735985 |
| Night010 | 44 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014284 | 0.025000 | 2.124070 |
| Night010 | 45 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014276 | 0.025000 | 2.450364 |

## Reproducibility

276 frozen Stage 2C metric rows reproduced with zero numeric difference. The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.
