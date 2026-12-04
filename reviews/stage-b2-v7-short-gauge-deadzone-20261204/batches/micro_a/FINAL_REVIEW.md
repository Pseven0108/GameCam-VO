# Stage B2-v7 micro_a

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
