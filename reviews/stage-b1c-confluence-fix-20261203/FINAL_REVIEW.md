# Stage B1c · Norm98SafeCap and Top25 Final BA

**Neither Top25 schedule passed the full B2 admission checks.** The experiment contains 39 new runs on seed 43, with 13 frozen parents. The eight-method comparison also includes 52 frozen B1b and Stage 2C outputs. B2 remains unstarted.

All three new arms share A5, per-frame z₀ = max(3 m, 1.5 × Q25), a 0.12 range-factor floor, and the valid-pixel P98 normalization. The online gamma budget targets 0.60 with a 2× multiplier cap and an absolute 0.010 cap that never reduces the existing base. The two Top25 schedules use the same filtered CleanStatic anchors for both Pass 1 supervision and gauge restoration. They differ in the allocation of the 19 native Final BA calls and the Pass 1 ceiling.

## Final full SE3 ATE on eight-method common support

Real sequences are in meters, and VIPER uses game units.

| Sequence | Parent | B1b Norm98 | B1b GammaBudget | B1b Confluence | Stage 2C SafeP1 | B1c NativeFinal | B1c Top25 7+12 | B1c Top25 4+15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | 0.48480 | 0.42997 | 0.44165 | 0.40433 | 0.41971 | 0.42902 | 0.31705 | 0.34632 |
| downtown3 | 0.31505 | 0.27916 | 0.33071 | 0.29811 | 0.27619 | 0.28009 | 0.27322 | 0.24365 |
| bonn_crowd | 0.03055 | 0.03053 | 0.02870 | 0.01608 | 0.01536 | 0.03173 | 0.01650 | 0.01598 |
| walking_xyz | 0.02209 | 0.01605 | 0.01478 | 0.01485 | 0.01561 | 0.01469 | 0.01337 | 0.01318 |
| walking_halfsphere | 0.01979 | 0.02068 | 0.01925 | 0.02642 | 0.02715 | 0.01951 | 0.02211 | 0.02206 |
| downtown2 | 0.59518 | 0.49775 | 0.52975 | 0.68745 | 0.71521 | 0.49887 | 0.47110 | 0.51995 |
| downtown6 | 1.19999 | 1.00175 | 1.07099 | 0.73035 | 0.73634 | 1.00071 | 0.49331 | 0.52422 |
| downtown7 | 0.72531 | 0.59799 | 0.56837 | 1.09581 | 0.81508 | 0.58352 | 0.43450 | 0.39199 |
| sitting_static | 0.01295 | 0.01305 | 0.01157 | 0.00489 | 0.00488 | 0.01013 | 0.00483 | 0.00489 |
| Day004 | 1.67965 | 2.72020 | 1.87306 | 0.61147 | 0.50017 | 2.71284 | 1.27816 | 1.49206 |
| Night010 | 34.86137 | 35.17341 | 34.97779 | 33.68542 | 34.60598 | 35.10698 | 34.97090 | 35.20203 |
| Rain031 | 4.36938 | 3.71984 | 6.85694 | 4.14937 | 2.40958 | 3.70563 | 2.73086 | 2.28351 |
| Snow034 | 2.90317 | 2.97879 | 2.98497 | 2.14665 | 2.11949 | 2.98048 | 2.38199 | 2.70439 |

## Target sequences on eight-method common support

Each cell gives alignment scale, SE3 ATE and Sim3 ATE in that order. The scale is the factor the evaluator applies to align predicted positions to GT.

| Sequence | Stage | Parent | B1b Norm98 | B1b GammaBudget | B1b Confluence | Stage 2C SafeP1 | B1c NativeFinal | B1c Top25 7+12 | B1c Top25 4+15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown6 | online_keyframes | 1.11200 / 1.80268 / 1.60849 | 1.10493 / 1.49727 / 1.28236 | 1.09964 / 1.70426 / 1.53836 | 1.09960 / 1.70425 / 1.53849 | 1.11197 / 1.80223 / 1.60808 | 1.10505 / 1.49306 / 1.27691 | 1.10497 / 1.49418 / 1.27855 | 1.10493 / 1.49516 / 1.27985 |
| downtown6 | final_full | 1.14738 / 1.19999 / 0.53157 | 1.11682 / 1.00175 / 0.48526 | 1.12653 / 1.07099 / 0.51169 | 1.07911 / 0.73035 / 0.39461 | 1.08055 / 0.73634 / 0.38945 | 1.11680 / 1.00071 / 0.48332 | 1.04239 / 0.49331 / 0.35649 | 1.04330 / 0.52422 / 0.39208 |
| downtown7 | online_keyframes | 1.12250 / 1.93393 / 1.72034 | 1.08850 / 1.57779 / 1.43187 | 1.02719 / 2.68629 / 2.67828 | 1.02701 / 2.68852 / 2.68062 | 1.12251 / 1.93398 / 1.72039 | 1.08832 / 1.57693 / 1.43148 | 1.08832 / 1.57715 / 1.43173 | 1.08833 / 1.57701 / 1.43154 |
| downtown7 | final_full | 1.09495 / 0.72531 / 0.16666 | 1.07890 / 0.59799 / 0.05531 | 1.05414 / 0.56837 / 0.38548 | 1.14953 / 1.09581 / 0.28360 | 1.11098 / 0.81508 / 0.05395 | 1.07687 / 0.58352 / 0.05169 | 1.05594 / 0.43450 / 0.05269 | 1.05012 / 0.39199 / 0.05170 |
| downtown2 | online_keyframes | 1.02803 / 0.66473 / 0.44912 | 1.02306 / 0.59332 / 0.43340 | 1.02516 / 0.62074 / 0.43677 | 1.02517 / 0.62029 / 0.43591 | 1.02803 / 0.66484 / 0.44919 | 1.02308 / 0.59231 / 0.43179 | 1.02308 / 0.59260 / 0.43206 | 1.02308 / 0.59351 / 0.43338 |
| downtown2 | final_full | 1.02694 / 0.59518 / 0.23908 | 1.02148 / 0.49775 / 0.23839 | 1.02360 / 0.52975 / 0.22628 | 1.03246 / 0.68745 / 0.21433 | 1.03428 / 0.71521 / 0.19306 | 1.02157 / 0.49887 / 0.23767 | 1.02155 / 0.47110 / 0.17284 | 1.02357 / 0.51995 / 0.20365 |
| walking_halfsphere | online_keyframes | 1.03613 / 0.02905 / 0.02370 | 1.05411 / 0.03385 / 0.02310 | 1.04773 / 0.03142 / 0.02248 | 1.04778 / 0.03144 / 0.02248 | 1.03612 / 0.02904 / 0.02369 | 1.04925 / 0.03220 / 0.02291 | 1.04926 / 0.03220 / 0.02291 | 1.04925 / 0.03221 / 0.02293 |
| walking_halfsphere | final_full | 1.02550 / 0.01979 / 0.01568 | 1.02848 / 0.02068 / 0.01571 | 1.02338 / 0.01925 / 0.01573 | 1.04616 / 0.02642 / 0.01544 | 1.04808 / 0.02715 / 0.01551 | 1.02445 / 0.01951 / 0.01569 | 1.03327 / 0.02211 / 0.01563 | 1.03295 / 0.02206 / 0.01570 |

## Canary SE3 and Sim3

Each cell gives SE3 ATE followed by Sim3 ATE in meters on eight-method common support.

| Sequence | Stage | Parent | B1b Norm98 | B1b GammaBudget | B1b Confluence | Stage 2C SafeP1 | B1c NativeFinal | B1c Top25 7+12 | B1c Top25 4+15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | online_keyframes | 0.54932 / 0.32733 | 0.49848 / 0.34738 | 0.51127 / 0.34749 | 0.51096 / 0.34730 | 0.54959 / 0.32778 | 0.49883 / 0.34757 | 0.49768 / 0.34609 | 0.49940 / 0.34831 |
| downtown1 | final_full | 0.48480 / 0.14670 | 0.42997 / 0.15926 | 0.44165 / 0.15516 | 0.40433 / 0.12354 | 0.41971 / 0.11097 | 0.42902 / 0.15907 | 0.31705 / 0.12425 | 0.34632 / 0.13495 |
| downtown3 | online_keyframes | 0.31083 / 0.16492 | 0.28174 / 0.16723 | 0.31760 / 0.15884 | 0.31800 / 0.15894 | 0.31097 / 0.16501 | 0.28139 / 0.16535 | 0.28114 / 0.16581 | 0.28109 / 0.16540 |
| downtown3 | final_full | 0.31505 / 0.13009 | 0.27916 / 0.14197 | 0.33071 / 0.15267 | 0.29811 / 0.13233 | 0.27619 / 0.13227 | 0.28009 / 0.14203 | 0.27322 / 0.16021 | 0.24365 / 0.16664 |
| bonn_crowd | online_keyframes | 0.02357 / 0.01726 | 0.02252 / 0.01724 | 0.02479 / 0.01881 | 0.02467 / 0.01877 | 0.02354 / 0.01727 | 0.02630 / 0.02000 | 0.02686 / 0.02048 | 0.02648 / 0.02026 |
| bonn_crowd | final_full | 0.03055 / 0.01287 | 0.03053 / 0.01305 | 0.02870 / 0.01301 | 0.01608 / 0.01319 | 0.01536 / 0.01294 | 0.03173 / 0.01289 | 0.01650 / 0.01335 | 0.01598 / 0.01312 |
| walking_xyz | online_keyframes | 0.02290 / 0.02056 | 0.02387 / 0.02148 | 0.02284 / 0.02110 | 0.02284 / 0.02110 | 0.02290 / 0.02056 | 0.02330 / 0.02131 | 0.02330 / 0.02131 | 0.02330 / 0.02131 |
| walking_xyz | final_full | 0.02209 / 0.01216 | 0.01605 / 0.01222 | 0.01478 / 0.01221 | 0.01485 / 0.01227 | 0.01561 / 0.01217 | 0.01469 / 0.01218 | 0.01337 / 0.01221 | 0.01318 / 0.01211 |
| sitting_static | online_keyframes | 0.00615 / 0.00505 | 0.00565 / 0.00541 | 0.00568 / 0.00531 | 0.00568 / 0.00531 | 0.00615 / 0.00505 | 0.00566 / 0.00535 | 0.00566 / 0.00535 | 0.00567 / 0.00535 |
| sitting_static | final_full | 0.01295 / 0.00477 | 0.01305 / 0.00476 | 0.01157 / 0.00477 | 0.00489 / 0.00477 | 0.00488 / 0.00477 | 0.01013 / 0.00479 | 0.00483 / 0.00478 | 0.00489 / 0.00482 |

## VIPER shape and scale

| Window | Metric | Parent | B1b Norm98 | B1b GammaBudget | B1b Confluence | Stage 2C SafeP1 | B1c NativeFinal | B1c Top25 7+12 | B1c Top25 4+15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Day004 | sim3_ate_rmse | 0.59222 | 0.79418 | 0.61285 | 0.35484 | 0.34339 | 0.79086 | 0.50044 | 0.67468 |
| Day004 | alignment_scale | 1.06955 | 1.12065 | 1.07901 | 1.02103 | 1.01527 | 1.12030 | 1.05114 | 1.05827 |
| Day004 | raw_path_ratio | 0.92368 | 0.88158 | 0.91571 | 0.97320 | 0.97842 | 0.88184 | 0.94445 | 0.93567 |
| Night010 | sim3_ate_rmse | 20.92054 | 33.53340 | 26.33879 | 23.10866 | 28.58726 | 31.16964 | 18.02621 | 32.71428 |
| Night010 | alignment_scale | 57.04565 | 38.16875 | 54.81985 | 12.54119 | 18.11656 | 49.76112 | 89.75538 | 83.30223 |
| Night010 | raw_path_ratio | 0.03978 | 0.06349 | 0.10984 | 0.22129 | 0.19044 | 0.05435 | 0.05001 | 0.04264 |
| Rain031 | sim3_ate_rmse | 1.22536 | 1.60192 | 0.92965 | 1.03881 | 1.09578 | 1.54940 | 1.52416 | 1.43102 |
| Rain031 | alignment_scale | 1.48672 | 1.35669 | 2.12436 | 1.45597 | 1.20100 | 1.35773 | 1.21554 | 1.16162 |
| Rain031 | raw_path_ratio | 0.66307 | 0.71756 | 0.46415 | 0.67736 | 0.82394 | 0.72045 | 0.80424 | 0.84367 |
| Snow034 | sim3_ate_rmse | 0.02302 | 0.02433 | 0.02455 | 0.02182 | 0.02080 | 0.02372 | 0.03628 | 0.03581 |
| Snow034 | alignment_scale | 1.41695 | 1.43250 | 1.43379 | 1.27808 | 1.27360 | 1.43285 | 1.31824 | 1.37759 |
| Snow034 | raw_path_ratio | 0.70524 | 0.69771 | 0.69706 | 0.78198 | 0.78475 | 0.69748 | 0.75772 | 0.72521 |

| Window | Candidate | SE3 vs Parent | SE3 vs SafeP1 | B1c reduction | SafeP1 reduction |
| --- | --- | --- | --- | --- | --- |
| Day004 | B1c NativeFinal | 1.615× | 5.424× | -61.5% | 70.2% |
| Rain031 | B1c NativeFinal | 0.848× | 1.538× | 15.2% | 44.9% |
| Snow034 | B1c NativeFinal | 1.027× | 1.406× | -2.7% | 27.0% |
| Day004 | B1c Top25 7+12 | 0.761× | 2.555× | 23.9% | 70.2% |
| Rain031 | B1c Top25 7+12 | 0.625× | 1.133× | 37.5% | 44.9% |
| Snow034 | B1c Top25 7+12 | 0.820× | 1.124× | 18.0% | 27.0% |
| Day004 | B1c Top25 4+15 | 0.888× | 2.983× | 11.2% | 70.2% |
| Rain031 | B1c Top25 4+15 | 0.523× | 0.948× | 47.7% | 44.9% |
| Snow034 | B1c Top25 4+15 | 0.932× | 1.276× | 6.8% | 27.0% |

## Filtered anchor and gauge evidence

Anchor depth medians come from reciprocal Metric3D disparity on the selected pixels. s_restore rescales the map and camera translation after Final BA. It is an internal gauge correction, separate from the evaluator’s alignment scale. Historical CleanStatic rows report their selected count in both count columns. They did not record depth medians.

| Sequence | Method | Selection | CS pixels | Anchors | CS median depth | Anchor median depth | s_restore |
| --- | --- | --- | --- | --- | --- | --- | --- |
| downtown6 | Stage 2C SafeP1 | clean_static | 1197245 | 1197245 | — | — | 1.02720 |
| downtown6 | B1b Confluence | clean_static | 1183709 | 1183709 | — | — | 1.02204 |
| downtown6 | B1c Top25 7+12 | top25 | 1185547 | 296568 | 2.152 | 1.493 | 1.02890 |
| downtown6 | B1c Top25 4+15 | top25 | 1185561 | 296573 | 2.152 | 1.493 | 1.03669 |
| downtown7 | Stage 2C SafeP1 | clean_static | 1119987 | 1119987 | — | — | 0.99104 |
| downtown7 | B1b Confluence | clean_static | 1108661 | 1108661 | — | — | 0.90835 |
| downtown7 | B1c Top25 7+12 | top25 | 1106509 | 276807 | 2.839 | 1.707 | 0.99676 |
| downtown7 | B1c Top25 4+15 | top25 | 1106519 | 276812 | 2.839 | 1.707 | 0.99717 |
| downtown2 | Stage 2C SafeP1 | clean_static | 1172583 | 1172583 | — | — | 0.99221 |
| downtown2 | B1b Confluence | clean_static | 1145564 | 1145564 | — | — | 0.99134 |
| downtown2 | B1c Top25 7+12 | top25 | 1150217 | 287763 | 2.490 | 1.720 | 0.99886 |
| downtown2 | B1c Top25 4+15 | top25 | 1150186 | 287749 | 2.490 | 1.720 | 0.99747 |
| walking_halfsphere | Stage 2C SafeP1 | clean_static | 340389 | 340389 | — | — | 0.97809 |
| walking_halfsphere | B1b Confluence | clean_static | 336935 | 336935 | — | — | 0.98071 |
| walking_halfsphere | B1c Top25 7+12 | top25 | 336668 | 84216 | 2.621 | 2.270 | 0.99035 |
| walking_halfsphere | B1c Top25 4+15 | top25 | 336675 | 84219 | 2.621 | 2.270 | 0.98749 |
| Day004 | Stage 2C SafeP1 | clean_static | 84880 | 84880 | — | — | 1.04149 |
| Day004 | B1b Confluence | clean_static | 84895 | 84895 | — | — | 1.04379 |
| Day004 | B1c Top25 7+12 | top25 | 85859 | 21482 | 6.549 | 3.961 | 1.05269 |
| Day004 | B1c Top25 4+15 | top25 | 85862 | 21482 | 6.549 | 3.961 | 1.05427 |
| Night010 | Stage 2C SafeP1 | clean_static | 97369 | 97369 | — | — | 1.21273 |
| Night010 | B1b Confluence | clean_static | 57475 | 57475 | — | — | 3.15405 |
| Night010 | B1c Top25 7+12 | top25 | 67428 | 16865 | 6.898 | 2.662 | 0.74517 |
| Night010 | B1c Top25 4+15 | top25 | 67808 | 16959 | 6.983 | 2.685 | 0.19058 |
| Rain031 | Stage 2C SafeP1 | clean_static | 78583 | 78583 | — | — | 1.29156 |
| Rain031 | B1b Confluence | clean_static | 82182 | 82182 | — | — | 1.28480 |
| Rain031 | B1c Top25 7+12 | top25 | 78468 | 19628 | 5.767 | 3.276 | 1.11784 |
| Rain031 | B1c Top25 4+15 | top25 | 78464 | 19629 | 5.765 | 3.276 | 1.18900 |
| Snow034 | Stage 2C SafeP1 | clean_static | 38829 | 38829 | — | — | 1.01574 |
| Snow034 | B1b Confluence | clean_static | 38795 | 38795 | — | — | 1.01577 |
| Snow034 | B1c Top25 7+12 | top25 | 38895 | 9731 | 14.462 | 4.765 | 1.01711 |
| Snow034 | B1c Top25 4+15 | top25 | 38894 | 9731 | 14.461 | 4.765 | 1.01635 |

## Preregistered gates and B2 recommendation

| Method | Support | Original 41 | Target SE3 | Target scale | Canary SE3 | Canary Sim3 | Static scale | Protected VIPER | Matches SafeP1 VIPER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1c NativeFinal | Own | 30/41 | 7/8 | 5/8 | 9/10 | 5/10 | 2/2 | 2/3 | 0/3 |
| B1c Top25 7+12 | Own | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 0/3 |
| B1c Top25 4+15 | Own | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 1/3 |
| B1c NativeFinal | Common 4 | 30/41 | 7/8 | 5/8 | 9/10 | 5/10 | 2/2 | 2/3 | 0/3 |
| B1c Top25 7+12 | Common 4 | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 0/3 |
| B1c Top25 4+15 | Common 4 | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 1/3 |
| B1c NativeFinal | Common 8 | 30/41 | 7/8 | 5/8 | 9/10 | 5/10 | 2/2 | 2/3 | 0/3 |
| B1c Top25 7+12 | Common 8 | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 0/3 |
| B1c Top25 4+15 | Common 8 | 31/41 | 6/8 | 5/8 | 9/10 | 6/10 | 2/2 | 3/3 | 1/3 |

| Method | Real final SE3 ≤ Parent | Real final Sim3 ≤ 1.05× Parent |
| --- | --- | --- |
| B1c NativeFinal | 8/9 | 7/9 |
| B1c Top25 7+12 | 8/9 | 8/9 |
| B1c Top25 4+15 | 8/9 | 8/9 |
| Stage 2C SafeP1 | 6/9 | 9/9 |

The primary report uses eight-method common support and retains the original four-method and own-support results. The B2 decision requires the original 41 checks and verifies the three protected VIPER outcomes against frozen SafeP1. Only nine of the twelve Stage 2C real sequences are present here. This design uses one seed.

## Contract and paired-run checks

All 104 scored runs cover their full input. The 39 new runs completed 52,816 weighted online BA calls and 741 native Final BA calls. Peak GPU use was 15,427 MiB. The independently rescored 195 historical sequence/arm/stage rows reproduce their frozen metrics. Both schedules passed initialization passthrough, native Final dispatch, flipped-depth reproducibility, and extension parity on the GPU.

Matched frontend traces have bitwise-identical pre-Final states in 0/26 new NativeFinal–Top25 pairs. The matched-frontend audit records the raw online translation differences that remain when comparing final schedules.

The output seal was verified before scoring. The remote RTX 3090 remained online, and its final receipt confirms cleanup and an idle GPU.
