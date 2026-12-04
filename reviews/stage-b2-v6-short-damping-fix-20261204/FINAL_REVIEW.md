# Stage B2-v6 short-range disparity damping

**STOPPED_AT_MICRO_GATE**. 6 new formal trajectories and one GPU contract probe. The terminal gate recorded FAIL.

## Phase decisions

| Batch | New | Reused | B2-v4 zero-ULP reuse | Decision | Reference rows reproduced |
| --- | --- | --- | --- | --- | --- |
| micro_a | 3 | 0 | 0 | FAIL | 36 |
| micro_b | 3 | 0 | 0 | FAIL | 36 |

## Run provenance

The operation used the user-authorized RTX 3090 clone on SSH port 31189. Both clean-short budgets and the conflict and long-range corners were exercised in one GPU contract run. The causal gate and gauge anchor ranking are frozen. The primary uses a unit short-range solver field and the contingent arm relaxes the scalar budget.


## micro_a

**FAIL**. 3 new trajectories and 0 sealed reuses. 0 candidate trajectories reuse authenticated zero-ULP B2-v4 runs.

## Stage 2C gate values

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 3/3 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 3/3 | — |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.027928 / 0.026315 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.028669 / 0.026019 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.026639 / 0.026060 |

## Simplex and budget telemetry

| Sequence | Seed | Mean online tau | Final tau | Final conflict | Final short | Final long | Final Pass 1 gamma |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 |
| bonn_balloon | 44 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 |
| bonn_balloon | 45 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.001000 |

## Bonn Balloon mean SE3 by support

The threshold is the frozen parent mean at full precision. The SE3 mean requires a positive margin.

| Support | Parent mean (m) | Candidate mean (m) | Candidate / parent |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | 0.0277296734 | 0.0277453987 | 1.0005670938 |
| PAIRWISE_INTERSECTION | 0.0277296734 | 0.0277453987 | 1.0005670938 |
| INTERSECTION_OF_ALL_THREE_METHODS | 0.0277296734 | 0.0277453987 | 1.0005670938 |

## Reproducibility

36 frozen Stage 2C metric rows reproduced with zero numeric difference. The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.


## micro_b

**FAIL**. 3 new trajectories and 0 sealed reuses. 0 candidate trajectories reuse authenticated zero-ULP B2-v4 runs.

## Stage 2C gate values

| Support | Gate | Passed | Failed cases |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Hardware_and_dispatch_audit | 3/3 | — |
| OWN_OUTPUT_SUPPORT | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| OWN_OUTPUT_SUPPORT | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| OWN_OUTPUT_SUPPORT | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| OWN_OUTPUT_SUPPORT | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| PAIRWISE_INTERSECTION | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| PAIRWISE_INTERSECTION | Hardware_and_dispatch_audit | 3/3 | — |
| PAIRWISE_INTERSECTION | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| PAIRWISE_INTERSECTION | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| PAIRWISE_INTERSECTION | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| PAIRWISE_INTERSECTION | Real_Sim3_single_pair_parent_ratio | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Complete_finite_100pct_prediction_coverage | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Hardware_and_dispatch_audit | 3/3 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_three_seed_mean_parent_ratio | 0/1 | bonn_balloon/mean |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_SE3_single_pair_parent_ratio | 2/3 | bonn_balloon/44 |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_three_seed_mean_parent_ratio | 1/1 | — |
| INTERSECTION_OF_ALL_THREE_METHODS | Real_Sim3_single_pair_parent_ratio | 3/3 | — |

## Final full comparison on pairwise common poses

Real ATE is in meters. VIPER ATE is in game units.

| Sequence | Seed | Parent SE3 / Sim3 | SafeP1 SE3 / Sim3 | Candidate SE3 / Sim3 |
| --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.028292 / 0.026525 | — | 0.026795 / 0.026088 |
| bonn_balloon | 44 | 0.027201 / 0.026446 | — | 0.028828 / 0.026072 |
| bonn_balloon | 45 | 0.027695 / 0.026452 | — | 0.027774 / 0.025994 |

## Simplex and budget telemetry

| Sequence | Seed | Mean online tau | Final tau | Final conflict | Final short | Final long | Final Pass 1 gamma |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | 43 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000450 |
| bonn_balloon | 44 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000450 |
| bonn_balloon | 45 | 0.000000 | 0.000000 | 0.000000 | 1.000000 | 0.000000 | 0.000450 |

## Bonn Balloon mean SE3 by support

The threshold is the frozen parent mean at full precision. The SE3 mean requires a positive margin.

| Support | Parent mean (m) | Candidate mean (m) | Candidate / parent |
| --- | --- | --- | --- |
| OWN_OUTPUT_SUPPORT | 0.0277296734 | 0.0277991704 | 1.0025062344 |
| PAIRWISE_INTERSECTION | 0.0277296734 | 0.0277991704 | 1.0025062344 |
| INTERSECTION_OF_ALL_THREE_METHODS | 0.0277296734 | 0.0277991704 | 1.0025062344 |

## Reproducibility

36 frozen Stage 2C metric rows reproduced with zero numeric difference. The complete phase was sealed before metric evaluation. The raw telemetry preserves each run’s original arm identity.
