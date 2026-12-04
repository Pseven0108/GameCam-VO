# Stage B2-v7 short-range gauge deadzone

**FULL_MATRIX_COMPLETED**. 37 new formal trajectories with the sealed Stage B2-v6a GPU contract. The terminal gate recorded PASS.

## Phase decisions

| Batch | New | Reused | B2-v4 zero-ULP reuse | Decision | Reference rows reproduced |
| --- | --- | --- | --- | --- | --- |
| micro_a | 3 | 0 | 0 | PASS | 36 |
| confirmation | 9 | 14 | 11 | PASS | 276 |
| full | 25 | 23 | 11 | PASS | 576 |

## Run provenance

The operation used the user-authorized RTX 3090 clone on SSH port 31189. The inherited GPU probe covers the unchanged CUDA kernel, online dispatch and weighted Pass 1. The v7 tests cover the new gauge deadzone and the unchanged consensus and similarity bounds.


## Zero-ULP B2-v4 reuse

11/11 candidates were admitted after 24716 call comparisons and rehashing 1887 source files.

| Sequence | Seed | Online calls | Final Pass 1 calls | Nonzero short calls | Strength max ULP | Gauge identical | All max ULP | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | 43 | 2482 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown2 | 43 | 3425 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown5 | 43 | 3093 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown5 | 44 | 3093 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown5 | 45 | 3093 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown7 | 43 | 3032 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown7 | 44 | 3032 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| downtown7 | 45 | 3032 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| train_010_00245-00308 | 43 | 119 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| train_010_00245-00308 | 44 | 119 | 7 | 0 | 0 | True | 0 | reuse_sealed |
| train_010_00245-00308 | 45 | 119 | 7 | 0 | 0 | True | 0 | reuse_sealed |

## micro_a

**PASS**. 3 new trajectories and 0 sealed reuses. 0 candidate trajectories reuse authenticated zero-ULP B2-v4 runs.

## Stage 2C gate values

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 1/1 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 3/3 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 1/1 | — |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 3/3 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 3/3 | — |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.027397 / 0.026197 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.027317 / 0.026137 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.027434 / 0.026189 |

## Simplex and budget telemetry

| Sequence | Seed | Mean online tau | Final tau | Final conflict | Final short | Final long | Final Pass 1 gamma | Gauge log deadzone | Applied gauge scale |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 1.001974 |
| bonn_balloon | 44 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 1.004923 |
| bonn_balloon | 45 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 | 0.000000 | 0.998965 |

## Bonn Balloon mean SE3 by support

The threshold is the frozen parent mean at full precision. The SE3 mean requires a positive margin.

| Support | Parent mean (m) | Candidate mean (m) | Candidate / parent |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | 0.0277296734 | 0.0273826046 | 0.9874838478 |
| PAIRWISE_INTERSECTION | 0.0277296734 | 0.0273826046 | 0.9874838478 |
| INTERSECTION_OF_ALL_THREE_METHODS | 0.0277296734 | 0.0273826046 | 0.9874838478 |

## Reproducibility

36 frozen Stage 2C metric rows reproduced with zero numeric difference. The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.


## confirmation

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


## full

**PASS**. 25 new trajectories and 23 sealed reuses. 11 candidate trajectories reuse authenticated zero-ULP B2-v4 runs.

## Stage 2C gate values

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 36/36 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 36/36 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 12/12 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 36/36 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 12/12 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 36/36 | — |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_mean_absolute_cap | 4/4 | — |
| OWN_OUTPUT_SUPPORT | Canary_real_SE3_worst_seed_absolute_cap | 4/4 | — |
| OWN_OUTPUT_SUPPORT | VIPER_internal_final_pre_anchor | 6/6 | — |
| OWN_OUTPUT_SUPPORT | VIPER_SE3_three_seed_mean_parent_ratio | 3/3 | — |
| OWN_OUTPUT_SUPPORT | VIPER_SE3_single_pair_parent_ratio | 9/9 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 36/36 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 36/36 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 12/12 | — |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 36/36 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 12/12 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 36/36 | — |
| PAIRWISE_INTERSECTION | Canary_real_SE3_mean_absolute_cap | 4/4 | — |
| PAIRWISE_INTERSECTION | Canary_real_SE3_worst_seed_absolute_cap | 4/4 | — |
| PAIRWISE_INTERSECTION | VIPER_internal_final_pre_anchor | 6/6 | — |
| PAIRWISE_INTERSECTION | VIPER_SE3_three_seed_mean_parent_ratio | 3/3 | — |
| PAIRWISE_INTERSECTION | VIPER_SE3_single_pair_parent_ratio | 9/9 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 36/36 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 36/36 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 12/12 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 36/36 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 12/12 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 36/36 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_mean_absolute_cap | 4/4 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Canary_real_SE3_worst_seed_absolute_cap | 4/4 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_internal_final_pre_anchor | 6/6 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_SE3_three_seed_mean_parent_ratio | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | VIPER_SE3_single_pair_parent_ratio | 9/9 | — |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| downtown1 | 43 | 0.484803 / 0.146704 | — | 0.382321 / 0.108412 |
| downtown3 | 43 | 0.315046 / 0.130085 | — | 0.275479 / 0.117840 |
| bonn_crowd | 43 | 0.030549 / 0.012865 | — | 0.015817 / 0.013146 |
| walking_xyz | 43 | 0.022091 / 0.012165 | — | 0.012334 / 0.012241 |
| Day004 | 43 | 1.679653 / 0.592225 | — | 0.427442 / 0.283282 |
| Night010 | 43 | 34.861374 / 20.920543 | — | 34.148842 / 28.044152 |
| Rain031 | 43 | 4.369376 / 1.225364 | — | 2.056507 / 1.605931 |
| Snow034 | 43 | 2.903173 / 0.023020 | — | 2.220595 / 0.020141 |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.027397 / 0.026197 |
| sitting_static | 43 | 0.012953 / 0.004769 | — | 0.004903 / 0.004767 |
| walking_halfsphere | 43 | 0.019794 / 0.015680 | — | 0.019709 / 0.015536 |
| downtown2 | 43 | 0.595181 / 0.239085 | — | 0.580396 / 0.189976 |
| downtown4 | 43 | 0.321029 / 0.306775 | — | 0.280352 / 0.278265 |
| downtown5 | 43 | 0.751241 / 0.259539 | — | 0.721262 / 0.249694 |
| downtown6 | 43 | 1.199993 / 0.531572 | — | 0.676024 / 0.357443 |
| downtown7 | 43 | 0.725313 / 0.166663 | — | 0.606854 / 0.053254 |
| downtown1 | 44 | 0.483559 / 0.149281 | — | 0.381055 / 0.109959 |
| downtown3 | 44 | 0.320497 / 0.127855 | — | 0.274627 / 0.120090 |
| bonn_crowd | 44 | 0.030490 / 0.013157 | — | 0.015628 / 0.013143 |
| walking_xyz | 44 | 0.017994 / 0.012157 | — | 0.012394 / 0.012172 |
| Day004 | 44 | 1.792983 / 0.655168 | — | 0.386422 / 0.318647 |
| Night010 | 44 | 35.028484 / 21.371371 | — | 33.787040 / 20.568153 |
| Rain031 | 44 | 4.134661 / 1.322509 | — | 1.770013 / 1.478616 |
| Snow034 | 44 | 2.367470 / 0.022718 | — | 1.745270 / 0.022388 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.027317 / 0.026137 |
| sitting_static | 44 | 0.012721 / 0.004777 | — | 0.004903 / 0.004768 |
| walking_halfsphere | 44 | 0.020148 / 0.015614 | — | 0.017896 / 0.015543 |
| downtown2 | 44 | 0.597238 / 0.241211 | — | 0.579571 / 0.188513 |
| downtown4 | 44 | 0.319670 / 0.302629 | — | 0.278754 / 0.276449 |
| downtown5 | 44 | 0.749387 / 0.259404 | — | 0.720859 / 0.249519 |
| downtown6 | 44 | 1.181917 / 0.525027 | — | 0.671669 / 0.344276 |
| downtown7 | 44 | 0.711502 / 0.161492 | — | 0.599600 / 0.053102 |
| downtown1 | 45 | 0.484546 / 0.147538 | — | 0.381976 / 0.108505 |
| downtown3 | 45 | 0.322975 / 0.129462 | — | 0.275355 / 0.117276 |
| bonn_crowd | 45 | 0.033733 / 0.013201 | — | 0.016210 / 0.013377 |
| walking_xyz | 45 | 0.023970 / 0.012118 | — | 0.012429 / 0.012210 |
| Day004 | 45 | 1.566789 / 0.530073 | — | 0.550827 / 0.225177 |
| Night010 | 45 | 34.696617 / 14.225643 | — | 32.434853 / 21.509846 |
| Rain031 | 45 | 4.606684 / 1.163535 | — | 1.480919 / 1.188822 |
| Snow034 | 45 | 2.290604 / 0.027564 | — | 1.591440 / 0.026415 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.027434 / 0.026189 |
| sitting_static | 45 | 0.013143 / 0.004773 | — | 0.004904 / 0.004769 |
| walking_halfsphere | 45 | 0.019457 / 0.015715 | — | 0.019474 / 0.015586 |
| downtown2 | 45 | 0.598084 / 0.239872 | — | 0.578842 / 0.189185 |
| downtown4 | 45 | 0.317476 / 0.300115 | — | 0.289403 / 0.286618 |
| downtown5 | 45 | 0.751281 / 0.259701 | — | 0.722645 / 0.249893 |
| downtown6 | 45 | 1.200369 / 0.529083 | — | 0.666818 / 0.374281 |
| downtown7 | 45 | 0.732894 / 0.175382 | — | 0.603200 / 0.053078 |

## Simplex and budget telemetry

| Sequence | Seed | Mean online tau | Final tau | Final conflict | Final short | Final long | Final Pass 1 gamma | Gauge log deadzone | Applied gauge scale |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | 44 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014412 | 0.025000 | 1.000000 |
| downtown1 | 45 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014411 | 0.025000 | 1.000000 |
| downtown2 | 44 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014020 | 0.025000 | 1.000000 |
| downtown2 | 45 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014018 | 0.025000 | 1.000000 |
| downtown3 | 43 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014049 | 0.025000 | 1.000000 |
| downtown3 | 44 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014052 | 0.025000 | 1.000000 |
| downtown3 | 45 | 1.000000 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014050 | 0.025000 | 1.000000 |
| downtown6 | 43 | 0.925107 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014147 | 0.025000 | 1.053725 |
| downtown6 | 44 | 0.921111 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014146 | 0.025000 | 1.052441 |
| downtown6 | 45 | 0.924877 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.014147 | 0.025000 | 1.058204 |
| sitting_static | 43 | 0.012431 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001140 | 0.025000 | 1.285048 |
| sitting_static | 44 | 0.012557 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001140 | 0.025000 | 1.280317 |
| sitting_static | 45 | 0.012441 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001140 | 0.025000 | 1.277868 |
| Day004 | 43 | 0.840764 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.013522 | 0.025000 | 1.053400 |
| Day004 | 44 | 0.654911 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.013520 | 0.025000 | 1.058628 |
| Day004 | 45 | 0.962206 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.013514 | 0.025000 | 1.057476 |
| Rain031 | 43 | 0.311965 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.209401 |
| Rain031 | 44 | 0.359668 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.226729 |
| Rain031 | 45 | 0.781704 | 1.000000 | 0.000000 | 0.000000 | 1.000000 | 0.013787 | 0.025000 | 1.392221 |
| Snow034 | 43 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| Snow034 | 44 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| Snow034 | 45 | 0.100047 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.010000 | 0.025000 | 1.000000 |
| walking_xyz | 43 | 0.000178 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001170 | 0.025000 | 1.000000 |
| walking_xyz | 44 | 0.000105 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001170 | 0.025000 | 1.000000 |
| walking_xyz | 45 | 0.000691 | 0.000000 | 1.000000 | 0.000000 | 0.000000 | 0.001169 | 0.025000 | 1.000000 |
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

## Three-seed means and sample standard deviations

| Sequence | Metric | M3D FocalFix | Stage 2C SafeP1 | ArmB2v7_ShortUnitGauge_Consensus |
| --- | --- | --- | --- | --- |
| downtown1 | se3_ate_rmse | 0.484303 ± 0.000656 | 0.419109 ± 0.000858 | 0.381784 ± 0.000654 |
| downtown1 | sim3_ate_rmse | 0.147841 ± 0.001315 | 0.111419 ± 0.001166 | 0.108958 ± 0.000868 |
| downtown3 | se3_ate_rmse | 0.319506 ± 0.004056 | 0.273771 ± 0.004125 | 0.275154 ± 0.000460 |
| downtown3 | sim3_ate_rmse | 0.129134 ± 0.001151 | 0.131205 ± 0.001790 | 0.118402 ± 0.001489 |
| bonn_crowd | se3_ate_rmse | 0.031591 ± 0.001856 | 0.015647 ± 0.000262 | 0.015885 ± 0.000297 |
| bonn_crowd | sim3_ate_rmse | 0.013075 ± 0.000183 | 0.013117 ± 0.000195 | 0.013222 ± 0.000134 |
| walking_xyz | se3_ate_rmse | 0.021352 ± 0.003056 | 0.015566 ± 0.000091 | 0.012386 ± 0.000048 |
| walking_xyz | sim3_ate_rmse | 0.012147 ± 0.000025 | 0.012118 ± 0.000046 | 0.012208 ± 0.000034 |
| Day004 | se3_ate_rmse | 1.679808 ± 0.113097 | 0.471076 ± 0.108779 | 0.454897 ± 0.085572 |
| Day004 | sim3_ate_rmse | 0.592489 ± 0.062548 | 0.333809 ± 0.046975 | 0.275702 ± 0.047194 |
| Night010 | se3_ate_rmse | 34.862158 ± 0.165935 | 34.192711 ± 0.443829 | 33.456911 ± 0.903426 |
| Night010 | sim3_ate_rmse | 18.839185 ± 4.001799 | 22.067896 ± 6.308715 | 23.374051 ± 4.071742 |
| Rain031 | se3_ate_rmse | 4.370240 ± 0.236013 | 2.072085 ± 0.369998 | 1.769146 ± 0.287795 |
| Rain031 | sim3_ate_rmse | 1.237136 ± 0.080138 | 1.152641 ± 0.061424 | 1.424456 ± 0.213764 |
| Snow034 | se3_ate_rmse | 2.520416 ± 0.333698 | 1.777560 ± 0.301905 | 1.852435 ± 0.327982 |
| Snow034 | sim3_ate_rmse | 0.024434 ± 0.002715 | 0.024258 ± 0.003149 | 0.022981 ± 0.003178 |
| bonn_balloon | se3_ate_rmse | 0.027730 ± 0.000546 | 0.027534 ± 0.000082 | 0.027383 ± 0.000059 |
| bonn_balloon | sim3_ate_rmse | 0.026474 ± 0.000044 | 0.026063 ± 0.000137 | 0.026174 ± 0.000032 |
| sitting_static | se3_ate_rmse | 0.012939 ± 0.000211 | 0.004876 ± 0.000002 | 0.004903 ± 0.000001 |
| sitting_static | sim3_ate_rmse | 0.004773 ± 0.000004 | 0.004764 ± 0.000004 | 0.004768 ± 0.000001 |
| walking_halfsphere | se3_ate_rmse | 0.019800 ± 0.000346 | 0.027015 ± 0.000165 | 0.019026 ± 0.000986 |
| walking_halfsphere | sim3_ate_rmse | 0.015670 ± 0.000051 | 0.015496 ± 0.000024 | 0.015555 ± 0.000027 |
| downtown2 | se3_ate_rmse | 0.596834 ± 0.001493 | 0.712070 ± 0.002738 | 0.579603 ± 0.000777 |
| downtown2 | sim3_ate_rmse | 0.240056 ± 0.001075 | 0.192942 ± 0.000177 | 0.189224 ± 0.000732 |
| downtown4 | se3_ate_rmse | 0.319392 ± 0.001793 | 0.248478 ± 0.001894 | 0.282836 ± 0.005743 |
| downtown4 | sim3_ate_rmse | 0.303173 ± 0.003363 | 0.237697 ± 0.001382 | 0.280444 ± 0.005423 |
| downtown5 | se3_ate_rmse | 0.750636 ± 0.001082 | 0.649505 ± 0.001831 | 0.721589 ± 0.000936 |
| downtown5 | sim3_ate_rmse | 0.259548 ± 0.000149 | 0.238921 ± 0.001112 | 0.249702 ± 0.000187 |
| downtown6 | se3_ate_rmse | 1.194093 ± 0.010546 | 0.734443 ± 0.002199 | 0.671503 ± 0.004605 |
| downtown6 | sim3_ate_rmse | 0.528561 ± 0.003303 | 0.379872 ± 0.008641 | 0.358667 ± 0.015040 |
| downtown7 | se3_ate_rmse | 0.723236 ± 0.010846 | 0.817957 ± 0.004776 | 0.603218 ± 0.003627 |
| downtown7 | sim3_ate_rmse | 0.167846 ± 0.007020 | 0.053222 ± 0.000627 | 0.053145 ± 0.000096 |

## Reproducibility

576 frozen Stage 2C metric rows reproduced with zero numeric difference. The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.
