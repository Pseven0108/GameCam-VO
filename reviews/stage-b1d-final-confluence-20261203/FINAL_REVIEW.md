# Stage B1d · Continuous Final BA weighting and deadzone gauge

**Stage B1d did not qualify an arm for Stage B2.** The seed-43 evaluation includes 39 new runs, 13 frozen parents and 91 other frozen comparisons. All 143 scored runs cover every input frame in the full trajectory.

All arms use A5, z₀ = max(3 m, 1.5 × Q25), a range-factor floor of 0.05, and valid-pixel Norm98. Top50 and Soft GentleCap target 0.50 online, with multiplier capped at 1.5 and effective gamma capped at max(base, 0.01). Soft PureNorm98 uses k = 1. Both initialization phases use the native kernel.

Top50 uses 7 native anchored calls at min(base, 0.005). The Soft arms use 7 CADP calls at the original gamma on all CleanStatic pixels with continuous strength. Every arm then uses 12 native free calls. Gauge estimation uses independent Top25 anchors with the frozen Top50 and CleanStatic fallbacks. The map and translations are scaled together only when |log(s)| exceeds 0.025.

## Final full trajectory error

Each cell gives SE3 and Sim3 ATE RMSE on eleven-method common support. Real errors are in meters and VIPER errors are in game units.

| Sequence | Parent | B1b Norm98 | B1b GammaBudget | B1b Confluence | Stage 2C SafeP1 | B1c NativeFinal | B1c Top25 7+12 | B1c Top25 4+15 | B1d Top50 | B1d Soft GentleCap | B1d Soft PureNorm98 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| downtown1 | 0.48480 / 0.14670 | 0.42997 / 0.15926 | 0.44165 / 0.15516 | 0.40433 / 0.12354 | 0.41971 / 0.11097 | 0.42902 / 0.15907 | 0.31705 / 0.12425 | 0.34632 / 0.13495 | 0.34368 / 0.12449 | 0.33732 / 0.12336 | 0.33766 / 0.12344 |
| downtown3 | 0.31505 / 0.13009 | 0.27916 / 0.14197 | 0.33071 / 0.15267 | 0.29811 / 0.13233 | 0.27619 / 0.13227 | 0.28009 / 0.14203 | 0.27322 / 0.16021 | 0.24365 / 0.16664 | 0.25478 / 0.14351 | 0.23741 / 0.13293 | 0.23578 / 0.13315 |
| bonn_crowd | 0.03055 / 0.01287 | 0.03053 / 0.01305 | 0.02870 / 0.01301 | 0.01608 / 0.01319 | 0.01536 / 0.01294 | 0.03173 / 0.01289 | 0.01650 / 0.01335 | 0.01598 / 0.01312 | 0.01577 / 0.01305 | 0.01598 / 0.01318 | 0.01586 / 0.01313 |
| walking_xyz | 0.02209 / 0.01216 | 0.01605 / 0.01222 | 0.01478 / 0.01221 | 0.01485 / 0.01227 | 0.01561 / 0.01217 | 0.01469 / 0.01218 | 0.01337 / 0.01221 | 0.01318 / 0.01211 | 0.01232 / 0.01224 | 0.01235 / 0.01224 | 0.01247 / 0.01225 |
| walking_halfsphere | 0.01979 / 0.01568 | 0.02068 / 0.01571 | 0.01925 / 0.01573 | 0.02642 / 0.01544 | 0.02715 / 0.01551 | 0.01951 / 0.01569 | 0.02211 / 0.01563 | 0.02206 / 0.01570 | 0.01872 / 0.01557 | 0.01932 / 0.01552 | 0.01947 / 0.01553 |
| downtown2 | 0.59518 / 0.23908 | 0.49775 / 0.23839 | 0.52975 / 0.22628 | 0.68745 / 0.21433 | 0.71521 / 0.19306 | 0.49887 / 0.23767 | 0.47110 / 0.17284 | 0.51995 / 0.20365 | 0.46118 / 0.16260 | 0.46655 / 0.17931 | 0.46702 / 0.18027 |
| downtown6 | 1.19999 / 0.53157 | 1.00175 / 0.48526 | 1.07099 / 0.51169 | 0.73035 / 0.39461 | 0.73634 / 0.38945 | 1.00071 / 0.48332 | 0.49331 / 0.35649 | 0.52422 / 0.39208 | 0.50619 / 0.35227 | 0.52389 / 0.35391 | 0.52470 / 0.35035 |
| downtown7 | 0.72531 / 0.16666 | 0.59799 / 0.05531 | 0.56837 / 0.38548 | 1.09581 / 0.28360 | 0.81508 / 0.05395 | 0.58352 / 0.05169 | 0.43450 / 0.05269 | 0.39199 / 0.05170 | 0.51400 / 0.05391 | 0.56203 / 0.05319 | 0.55502 / 0.05333 |
| sitting_static | 0.01295 / 0.00477 | 0.01305 / 0.00476 | 0.01157 / 0.00477 | 0.00489 / 0.00477 | 0.00488 / 0.00477 | 0.01013 / 0.00479 | 0.00483 / 0.00478 | 0.00489 / 0.00482 | 0.00483 / 0.00475 | 0.00488 / 0.00477 | 0.00489 / 0.00478 |
| Day004 | 1.67965 / 0.59222 | 2.72020 / 0.79418 | 1.87306 / 0.61285 | 0.61147 / 0.35484 | 0.50017 / 0.34339 | 2.71284 / 0.79086 | 1.27816 / 0.50044 | 1.49206 / 0.67468 | 0.97886 / 0.40319 | 0.65384 / 0.37918 | 0.65855 / 0.37890 |
| Night010 | 34.86137 / 20.92054 | 35.17341 / 33.53340 | 34.97779 / 26.33879 | 33.68542 / 23.10866 | 34.60598 / 28.58726 | 35.10698 / 31.16964 | 34.97090 / 18.02621 | 35.20203 / 32.71428 | 35.13491 / 32.85717 | 35.01796 / 32.18994 | 34.81684 / 18.42104 |
| Rain031 | 4.36938 / 1.22536 | 3.71984 / 1.60192 | 6.85694 / 0.92965 | 4.14937 / 1.03881 | 2.40958 / 1.09578 | 3.70563 / 1.54940 | 2.73086 / 1.52416 | 2.28351 / 1.43102 | 2.75605 / 1.67661 | 2.58068 / 1.62264 | 2.45161 / 1.61295 |
| Snow034 | 2.90317 / 0.02302 | 2.97879 / 0.02433 | 2.98497 / 0.02455 | 2.14665 / 0.02182 | 2.11949 / 0.02080 | 2.98048 / 0.02372 | 2.38199 / 0.03628 | 2.70439 / 0.03581 | 2.34807 / 0.02099 | 2.45213 / 0.02098 | 2.45017 / 0.02080 |

## B2 focus comparisons

The Bonn historical Norm98 online ratios are 0.95549× SE3 and 0.99866× Sim3 on eleven-method common support. The four Downtown comparisons use the better of the two B1c Top25 references for each sequence. The table reports the exact SafeP1 gap for each protected VIPER window.

| Method | Sequence | Stage | Metric | Reference | Candidate | Reference value | Ratio | Limit | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1d Top50 | bonn_crowd | online_keyframes | se3_ate_rmse | Parent | 0.023667 | 0.023573 | 1.00401 | 1.05 | PASS |
| B1d Top50 | bonn_crowd | online_keyframes | sim3_ate_rmse | Parent | 0.018081 | 0.017265 | 1.04726 | 1.05 | PASS |
| B1d Top50 | walking_halfsphere | final_full | se3_ate_rmse | Parent | 0.018720 | 0.019794 | 0.94577 | 1.00 | PASS |
| B1d Top50 | downtown3 | final_full | sim3_ate_rmse | Parent | 0.143510 | 0.130085 | 1.10320 | 1.05 | FAIL |
| B1d Top50 | downtown1 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.343683 | 0.317049 | 1.08401 | 1.00 | FAIL |
| B1d Top50 | downtown2 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.461185 | 0.471102 | 0.97895 | 1.00 | PASS |
| B1d Top50 | downtown6 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.506186 | 0.493307 | 1.02611 | 1.00 | FAIL |
| B1d Top50 | downtown7 | final_full | se3_ate_rmse | B1c Top25 4+15 | 0.514000 | 0.391987 | 1.31127 | 1.00 | FAIL |
| B1d Top50 | Day004 | final_full | se3_ate_rmse | Parent | 0.978864 | 1.679653 | 0.58278 | 1.00 | PASS |
| B1d Top50 | Day004 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 0.978864 | 0.500168 | 1.95707 | 1.00 | FAIL |
| B1d Top50 | Rain031 | final_full | se3_ate_rmse | Parent | 2.756047 | 4.369376 | 0.63076 | 1.00 | PASS |
| B1d Top50 | Rain031 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.756047 | 2.409581 | 1.14379 | 1.00 | FAIL |
| B1d Top50 | Snow034 | final_full | se3_ate_rmse | Parent | 2.348072 | 2.903173 | 0.80880 | 1.00 | PASS |
| B1d Top50 | Snow034 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.348072 | 2.119490 | 1.10785 | 1.00 | FAIL |
| B1d Soft GentleCap | bonn_crowd | online_keyframes | se3_ate_rmse | Parent | 0.023853 | 0.023573 | 1.01188 | 1.05 | PASS |
| B1d Soft GentleCap | bonn_crowd | online_keyframes | sim3_ate_rmse | Parent | 0.018074 | 0.017265 | 1.04689 | 1.05 | PASS |
| B1d Soft GentleCap | walking_halfsphere | final_full | se3_ate_rmse | Parent | 0.019321 | 0.019794 | 0.97611 | 1.00 | PASS |
| B1d Soft GentleCap | downtown3 | final_full | sim3_ate_rmse | Parent | 0.132932 | 0.130085 | 1.02188 | 1.05 | PASS |
| B1d Soft GentleCap | downtown1 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.337324 | 0.317049 | 1.06395 | 1.00 | FAIL |
| B1d Soft GentleCap | downtown2 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.466546 | 0.471102 | 0.99033 | 1.00 | PASS |
| B1d Soft GentleCap | downtown6 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.523892 | 0.493307 | 1.06200 | 1.00 | FAIL |
| B1d Soft GentleCap | downtown7 | final_full | se3_ate_rmse | B1c Top25 4+15 | 0.562032 | 0.391987 | 1.43380 | 1.00 | FAIL |
| B1d Soft GentleCap | Day004 | final_full | se3_ate_rmse | Parent | 0.653843 | 1.679653 | 0.38927 | 1.00 | PASS |
| B1d Soft GentleCap | Day004 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 0.653843 | 0.500168 | 1.30725 | 1.00 | FAIL |
| B1d Soft GentleCap | Rain031 | final_full | se3_ate_rmse | Parent | 2.580684 | 4.369376 | 0.59063 | 1.00 | PASS |
| B1d Soft GentleCap | Rain031 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.580684 | 2.409581 | 1.07101 | 1.00 | FAIL |
| B1d Soft GentleCap | Snow034 | final_full | se3_ate_rmse | Parent | 2.452135 | 2.903173 | 0.84464 | 1.00 | PASS |
| B1d Soft GentleCap | Snow034 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.452135 | 2.119490 | 1.15695 | 1.00 | FAIL |
| B1d Soft PureNorm98 | bonn_crowd | online_keyframes | se3_ate_rmse | Parent | 0.022955 | 0.023573 | 0.97378 | 1.05 | PASS |
| B1d Soft PureNorm98 | bonn_crowd | online_keyframes | sim3_ate_rmse | Parent | 0.017615 | 0.017265 | 1.02032 | 1.05 | PASS |
| B1d Soft PureNorm98 | walking_halfsphere | final_full | se3_ate_rmse | Parent | 0.019471 | 0.019794 | 0.98370 | 1.00 | PASS |
| B1d Soft PureNorm98 | downtown3 | final_full | sim3_ate_rmse | Parent | 0.133147 | 0.130085 | 1.02353 | 1.05 | PASS |
| B1d Soft PureNorm98 | downtown1 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.337656 | 0.317049 | 1.06500 | 1.00 | FAIL |
| B1d Soft PureNorm98 | downtown2 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.467025 | 0.471102 | 0.99135 | 1.00 | PASS |
| B1d Soft PureNorm98 | downtown6 | final_full | se3_ate_rmse | B1c Top25 7+12 | 0.524702 | 0.493307 | 1.06364 | 1.00 | FAIL |
| B1d Soft PureNorm98 | downtown7 | final_full | se3_ate_rmse | B1c Top25 4+15 | 0.555023 | 0.391987 | 1.41592 | 1.00 | FAIL |
| B1d Soft PureNorm98 | Day004 | final_full | se3_ate_rmse | Parent | 0.658554 | 1.679653 | 0.39208 | 1.00 | PASS |
| B1d Soft PureNorm98 | Day004 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 0.658554 | 0.500168 | 1.31667 | 1.00 | FAIL |
| B1d Soft PureNorm98 | Rain031 | final_full | se3_ate_rmse | Parent | 2.451613 | 4.369376 | 0.56109 | 1.00 | PASS |
| B1d Soft PureNorm98 | Rain031 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.451613 | 2.409581 | 1.01744 | 1.00 | FAIL |
| B1d Soft PureNorm98 | Snow034 | final_full | se3_ate_rmse | Parent | 2.450166 | 2.903173 | 0.84396 | 1.00 | PASS |
| B1d Soft PureNorm98 | Snow034 | final_full | se3_ate_rmse | Stage 2C SafeP1 | 2.450166 | 2.119490 | 1.15602 | 1.00 | FAIL |

| VIPER | Candidate | Candidate SE3 reduction | SafeP1 SE3 reduction | Candidate / SafeP1 |
| --- | --- | --- | --- | --- |
| Day004 | B1d Top50 | 41.72% | 70.22% | 1.95707× |
| Day004 | B1d Soft GentleCap | 61.07% | 70.22% | 1.30725× |
| Day004 | B1d Soft PureNorm98 | 60.79% | 70.22% | 1.31667× |
| Rain031 | B1d Top50 | 36.92% | 44.85% | 1.14379× |
| Rain031 | B1d Soft GentleCap | 40.94% | 44.85% | 1.07101× |
| Rain031 | B1d Soft PureNorm98 | 43.89% | 44.85% | 1.01744× |
| Snow034 | B1d Top50 | 19.12% | 26.99% | 1.10785× |
| Snow034 | B1d Soft GentleCap | 15.54% | 26.99% | 1.15695× |
| Snow034 | B1d Soft PureNorm98 | 15.60% | 26.99% | 1.15602× |

## Gauge and Night diagnostics

The estimated disparity ratio and applied gauge factor are separate from the GT alignment scale. Night and Snow internal disparity ratios use the same median final-to-pre disparity statistic as Stage 2C.

| Sequence | Arm | Pass 1 filter | Pass 1 pixels | Gauge filter | Gauge pixels | Estimated s | Applied s | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_crowd | B1d Soft GentleCap | clean_static_soft | 233433 | top25 | 58394 | 0.89622 | 0.89622 | apply |
| bonn_crowd | B1d Soft PureNorm98 | clean_static_soft | 233400 | top25 | 58386 | 0.89380 | 0.89380 | apply |
| bonn_crowd | B1d Top50 | top50 | 116731 | top25 | 58392 | 0.90208 | 0.90208 | apply |
| downtown1 | B1d Soft GentleCap | clean_static_soft | 1009775 | top25 | 252588 | 1.00197 | 1.00000 | skip |
| downtown1 | B1d Soft PureNorm98 | clean_static_soft | 1009779 | top25 | 252593 | 1.00205 | 1.00000 | skip |
| downtown1 | B1d Top50 | top50 | 504992 | top25 | 252594 | 1.00204 | 1.00000 | skip |
| downtown2 | B1d Soft GentleCap | clean_static_soft | 1146849 | top25 | 286918 | 0.99885 | 1.00000 | skip |
| downtown2 | B1d Soft PureNorm98 | clean_static_soft | 1146866 | top25 | 286913 | 0.99910 | 1.00000 | skip |
| downtown2 | B1d Top50 | top50 | 573542 | top25 | 286902 | 0.99943 | 1.00000 | skip |
| downtown3 | B1d Soft GentleCap | clean_static_soft | 731211 | top25 | 182941 | 0.99954 | 1.00000 | skip |
| downtown3 | B1d Soft PureNorm98 | clean_static_soft | 731228 | top25 | 182944 | 0.99931 | 1.00000 | skip |
| downtown3 | B1d Top50 | top50 | 365709 | top25 | 182941 | 0.99863 | 1.00000 | skip |
| downtown6 | B1d Soft GentleCap | clean_static_soft | 1184562 | top25 | 296314 | 1.03976 | 1.03976 | apply |
| downtown6 | B1d Soft PureNorm98 | clean_static_soft | 1184577 | top25 | 296317 | 1.03922 | 1.03922 | apply |
| downtown6 | B1d Top50 | top50 | 592391 | top25 | 296308 | 1.03323 | 1.03323 | apply |
| downtown7 | B1d Soft GentleCap | clean_static_soft | 1105902 | top25 | 276656 | 0.98610 | 1.00000 | skip |
| downtown7 | B1d Soft PureNorm98 | clean_static_soft | 1105901 | top25 | 276662 | 0.98530 | 1.00000 | skip |
| downtown7 | B1d Top50 | top50 | 553085 | top25 | 276661 | 0.98986 | 1.00000 | skip |
| sitting_static | B1d Soft GentleCap | clean_static_soft | 238417 | top25 | 59633 | 1.34259 | 1.34259 | apply |
| sitting_static | B1d Soft PureNorm98 | clean_static_soft | 238175 | top25 | 59574 | 1.37330 | 1.37330 | apply |
| sitting_static | B1d Top50 | top50 | 119230 | top25 | 59636 | 1.39023 | 1.39023 | apply |
| Day004 | B1d Soft GentleCap | clean_static_soft | 85848 | top25 | 21480 | 1.07382 | 1.07382 | apply |
| Day004 | B1d Soft PureNorm98 | clean_static_soft | 85841 | top25 | 21477 | 1.07355 | 1.07355 | apply |
| Day004 | B1d Top50 | top50 | 42937 | top25 | 21480 | 1.06035 | 1.06035 | apply |
| Night010 | B1d Soft GentleCap | clean_static_soft | 68549 | top25 | 17145 | 0.72841 | 0.72841 | apply |
| Night010 | B1d Soft PureNorm98 | clean_static_soft | 66320 | top25 | 16587 | 0.40595 | 0.40595 | apply |
| Night010 | B1d Top50 | top50 | 35808 | top25 | 17910 | 0.53683 | 0.53683 | apply |
| Rain031 | B1d Soft GentleCap | clean_static_soft | 78435 | top25 | 19624 | 1.17575 | 1.17575 | apply |
| Rain031 | B1d Soft PureNorm98 | clean_static_soft | 78426 | top25 | 19624 | 1.19416 | 1.19416 | apply |
| Rain031 | B1d Top50 | top50 | 39225 | top25 | 19623 | 1.14611 | 1.14611 | apply |
| Snow034 | B1d Soft GentleCap | clean_static_soft | 38879 | top25 | 9727 | 1.01856 | 1.00000 | skip |
| Snow034 | B1d Soft PureNorm98 | clean_static_soft | 38879 | top25 | 9727 | 1.01817 | 1.00000 | skip |
| Snow034 | B1d Top50 | top50 | 19445 | top25 | 9728 | 1.01919 | 1.00000 | skip |
| walking_halfsphere | B1d Soft GentleCap | clean_static_soft | 336437 | top25 | 84164 | 0.99581 | 1.00000 | skip |
| walking_halfsphere | B1d Soft PureNorm98 | clean_static_soft | 336105 | top25 | 84072 | 0.99638 | 1.00000 | skip |
| walking_halfsphere | B1d Top50 | top50 | 168257 | top25 | 84163 | 0.99226 | 1.00000 | skip |
| walking_xyz | B1d Soft GentleCap | clean_static_soft | 250065 | top25 | 62558 | 0.99928 | 1.00000 | skip |
| walking_xyz | B1d Soft PureNorm98 | clean_static_soft | 249771 | top25 | 62478 | 1.00167 | 1.00000 | skip |
| walking_xyz | B1d Top50 | top50 | 125059 | top25 | 62554 | 0.99651 | 1.00000 | skip |

| Night method | SE3 | Sim3 | Alignment scale | Raw path ratio | Final / pre disparity |
| --- | --- | --- | --- | --- | --- |
| Parent | 34.86137 | 20.92054 | 57.04565 | 0.03978 | — |
| B1b Norm98 | 35.17341 | 33.53340 | 38.16875 | 0.06349 | — |
| B1b GammaBudget | 34.97779 | 26.33879 | 54.81985 | 0.10984 | — |
| B1b Confluence | 33.68542 | 23.10866 | 12.54119 | 0.22129 | 0.85952 |
| Stage 2C SafeP1 | 34.60598 | 28.58726 | 18.11656 | 0.19044 | 0.99133 |
| B1c NativeFinal | 35.10698 | 31.16964 | 49.76112 | 0.05435 | — |
| B1c Top25 7+12 | 34.97090 | 18.02621 | 89.75538 | 0.05001 | 2.31463 |
| B1c Top25 4+15 | 35.20203 | 32.71428 | 83.30223 | 0.04264 | 1.54243 |
| B1d Top50 | 35.13491 | 32.85717 | 36.48595 | 0.08526 | 1.75986 |
| B1d Soft GentleCap | 35.01796 | 32.18994 | 23.77622 | 0.10609 | 1.37271 |
| B1d Soft PureNorm98 | 34.81684 | 18.42104 | 57.62684 | 0.07569 | 1.87890 |

## B2 admission and 41-check list

| Arm | Support | Preregistered gates |
| --- | --- | --- |
| B1d Top50 | OWN_OUTPUT_SUPPORT | 35/41 |
| B1d Soft GentleCap | OWN_OUTPUT_SUPPORT | 35/41 |
| B1d Soft PureNorm98 | OWN_OUTPUT_SUPPORT | 35/41 |
| B1d Top50 | INTERSECTION_OF_ALL_FOUR_METHODS | 35/41 |
| B1d Soft GentleCap | INTERSECTION_OF_ALL_FOUR_METHODS | 35/41 |
| B1d Soft PureNorm98 | INTERSECTION_OF_ALL_FOUR_METHODS | 35/41 |
| B1d Top50 | INTERSECTION_OF_ALL_ELEVEN_METHODS | 35/41 |
| B1d Soft GentleCap | INTERSECTION_OF_ALL_ELEVEN_METHODS | 35/41 |
| B1d Soft PureNorm98 | INTERSECTION_OF_ALL_ELEVEN_METHODS | 35/41 |

The checklist uses eleven-method common support. The CSV contains each value and threshold for all three supports.

| Sequence | Stage | Check | B1d Top50 | B1d Soft GentleCap | B1d Soft PureNorm98 |
| --- | --- | --- | --- | --- | --- |
| downtown1 | online_keyframes | CANARY_SE3_NONREGRESSION | PASS 0.90748 / 1.05 | PASS 0.90456 / 1.05 | PASS 0.90627 / 1.05 |
| downtown1 | online_keyframes | CANARY_SIM3_NONREGRESSION | FAIL 1.0613 / 1.05 | FAIL 1.0553 / 1.05 | FAIL 1.0587 / 1.05 |
| downtown1 | final_full | CANARY_SE3_NONREGRESSION | PASS 0.70891 / 1.05 | PASS 0.6958 / 1.05 | PASS 0.69648 / 1.05 |
| downtown1 | final_full | CANARY_SIM3_NONREGRESSION | PASS 0.84861 / 1.05 | PASS 0.8409 / 1.05 | PASS 0.84141 / 1.05 |
| downtown3 | online_keyframes | CANARY_SE3_NONREGRESSION | PASS 0.90611 / 1.05 | PASS 0.9068 / 1.05 | PASS 0.90568 / 1.05 |
| downtown3 | online_keyframes | CANARY_SIM3_NONREGRESSION | PASS 1.0152 / 1.05 | PASS 1.0081 / 1.05 | PASS 1.0152 / 1.05 |
| downtown3 | final_full | CANARY_SE3_NONREGRESSION | PASS 0.80871 / 1.05 | PASS 0.75358 / 1.05 | PASS 0.7484 / 1.05 |
| downtown3 | final_full | CANARY_SIM3_NONREGRESSION | FAIL 1.1032 / 1.05 | PASS 1.0219 / 1.05 | PASS 1.0235 / 1.05 |
| bonn_crowd | online_keyframes | CANARY_SE3_NONREGRESSION | PASS 1.004 / 1.05 | PASS 1.0119 / 1.05 | PASS 0.97378 / 1.05 |
| bonn_crowd | online_keyframes | CANARY_SIM3_NONREGRESSION | PASS 1.0473 / 1.05 | PASS 1.0469 / 1.05 | PASS 1.0203 / 1.05 |
| bonn_crowd | final_full | CANARY_SE3_NONREGRESSION | PASS 0.51617 / 1.05 | PASS 0.52315 / 1.05 | PASS 0.51914 / 1.05 |
| bonn_crowd | final_full | CANARY_SIM3_NONREGRESSION | PASS 1.0147 / 1.05 | PASS 1.0242 / 1.05 | PASS 1.0208 / 1.05 |
| walking_xyz | online_keyframes | CANARY_SE3_NONREGRESSION | PASS 1.0282 / 1.05 | PASS 1.0279 / 1.05 | PASS 1.0419 / 1.05 |
| walking_xyz | online_keyframes | CANARY_SIM3_NONREGRESSION | PASS 1.0414 / 1.05 | PASS 1.0412 / 1.05 | PASS 1.0449 / 1.05 |
| walking_xyz | final_full | CANARY_SE3_NONREGRESSION | PASS 0.55774 / 1.05 | PASS 0.55911 / 1.05 | PASS 0.5643 / 1.05 |
| walking_xyz | final_full | CANARY_SIM3_NONREGRESSION | PASS 1.006 / 1.05 | PASS 1.0064 / 1.05 | PASS 1.0072 / 1.05 |
| walking_halfsphere | online_keyframes | TARGET_SE3_IMPROVEMENT | FAIL 1.1293 / 1 | FAIL 1.1291 / 1 | FAIL 1.1663 / 1 |
| walking_halfsphere | online_keyframes | TARGET_ABS_LOG_SCALE | FAIL 0.049864 / 0.031945 | FAIL 0.04986 / 0.031945 | FAIL 0.052787 / 0.031945 |
| walking_halfsphere | final_full | TARGET_SE3_IMPROVEMENT | PASS 0.94577 / 1 | PASS 0.97611 / 1 | PASS 0.9837 / 1 |
| walking_halfsphere | final_full | TARGET_ABS_LOG_SCALE | PASS 0.021639 / 0.022662 | FAIL 0.023988 / 0.022662 | FAIL 0.024463 / 0.022662 |
| downtown2 | online_keyframes | TARGET_SE3_IMPROVEMENT | PASS 0.89226 / 1 | PASS 0.89036 / 1 | PASS 0.8901 / 1 |
| downtown2 | online_keyframes | TARGET_ABS_LOG_SCALE | PASS 0.022803 / 0.024877 | PASS 0.022805 / 0.024877 | PASS 0.022821 / 0.024877 |
| downtown2 | final_full | TARGET_SE3_IMPROVEMENT | PASS 0.77487 / 1 | PASS 0.78387 / 1 | PASS 0.78468 / 1 |
| downtown2 | final_full | TARGET_ABS_LOG_SCALE | PASS 0.020991 / 0.023926 | PASS 0.020949 / 0.023926 | PASS 0.020954 / 0.023926 |
| downtown6 | online_keyframes | TARGET_SE3_IMPROVEMENT | PASS 0.8325 / 1 | PASS 0.83183 / 1 | PASS 0.82952 / 1 |
| downtown6 | online_keyframes | TARGET_ABS_LOG_SCALE | FAIL 0.099265 / 0.095543 | FAIL 0.099459 / 0.095543 | FAIL 0.099924 / 0.095543 |
| downtown6 | final_full | TARGET_SE3_IMPROVEMENT | PASS 0.42182 / 1 | PASS 0.43658 / 1 | PASS 0.43725 / 1 |
| downtown6 | final_full | TARGET_ABS_LOG_SCALE | PASS 0.044318 / 0.12373 | PASS 0.047163 / 0.12373 | PASS 0.047702 / 0.12373 |
| downtown7 | online_keyframes | TARGET_SE3_IMPROVEMENT | PASS 0.81598 / 1 | PASS 0.81589 / 1 | PASS 0.81582 / 1 |
| downtown7 | online_keyframes | TARGET_ABS_LOG_SCALE | PASS 0.084768 / 0.10401 | PASS 0.084734 / 0.10401 | PASS 0.084791 / 0.10401 |
| downtown7 | final_full | TARGET_SE3_IMPROVEMENT | PASS 0.70866 / 1 | PASS 0.77488 / 1 | PASS 0.76522 / 1 |
| downtown7 | final_full | TARGET_ABS_LOG_SCALE | PASS 0.06484 / 0.081638 | PASS 0.071195 / 0.081638 | PASS 0.070265 / 0.081638 |
| sitting_static | online_keyframes | CANARY_SE3_NONREGRESSION | PASS 0.91936 / 1.05 | PASS 0.91943 / 1.05 | PASS 0.91836 / 1.05 |
| sitting_static | online_keyframes | CANARY_SIM3_NONREGRESSION | FAIL 1.0667 / 1.05 | FAIL 1.0667 / 1.05 | FAIL 1.0716 / 1.05 |
| sitting_static | online_keyframes | STATIC_SCALE_RATIO | PASS 1.0444 / 2 | PASS 1.0444 / 2 | PASS 1.047 / 2 |
| sitting_static | final_full | CANARY_SE3_NONREGRESSION | PASS 0.37282 / 1.05 | PASS 0.37664 / 1.05 | PASS 0.37745 / 1.05 |
| sitting_static | final_full | CANARY_SIM3_NONREGRESSION | PASS 0.99663 / 1.05 | PASS 0.99949 / 1.05 | PASS 1.0025 / 1.05 |
| sitting_static | final_full | STATIC_SCALE_RATIO | PASS 1.496 / 2 | PASS 1.5032 / 2 | PASS 1.5025 / 2 |
| Day004 | final_full | VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION | PASS 0.58278 / 1.05 | PASS 0.38927 / 1.05 | PASS 0.39208 / 1.05 |
| Rain031 | final_full | VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION | PASS 0.63076 / 1.05 | PASS 0.59063 / 1.05 | PASS 0.56109 / 1.05 |
| Snow034 | final_full | VIPER_DAY_RAIN_SNOW_SE3_NONREGRESSION | PASS 0.8088 / 1.05 | PASS 0.84464 / 1.05 | PASS 0.84396 / 1.05 |

## Stage 2C final-full checklist at seed 43

This evaluates the nine present real sequences and four VIPER windows. Each mean check uses seed 43 as a proxy, and the observed SE3 is compared with the absolute cap where applicable. The full Stage 2C protocol uses 12 real sequences and three seeds. The dispatch audit verifies the B1d contract of 19 native calls or 7 weighted and 12 native calls.

| Arm | Applicable checks passed |
| --- | --- |
| B1d Top50 | 51/54 |
| B1d Soft GentleCap | 53/54 |
| B1d Soft PureNorm98 | 53/54 |

| Sequence | Stage | Check | B1d Top50 | B1d Soft GentleCap | B1d Soft PureNorm98 |
| --- | --- | --- | --- | --- | --- |
| downtown1 | final_full | Real SE3 mean proxy | PASS 0.70891 / 1 | PASS 0.6958 / 1 | PASS 0.69648 / 1 |
| downtown1 | final_full | Real SE3 seed pair | PASS 0.70891 / 1.05 | PASS 0.6958 / 1.05 | PASS 0.69648 / 1.05 |
| downtown1 | final_full | Real Sim3 mean proxy | PASS 0.84861 / 1.05 | PASS 0.8409 / 1.05 | PASS 0.84141 / 1.05 |
| downtown1 | final_full | Real Sim3 seed pair | PASS 0.84861 / 1.1 | PASS 0.8409 / 1.1 | PASS 0.84141 / 1.1 |
| downtown1 | final_full | Real SE3 absolute cap | PASS 0.34368 / 0.45 | PASS 0.33732 / 0.45 | PASS 0.33766 / 0.45 |
| downtown1 | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| downtown3 | final_full | Real SE3 mean proxy | PASS 0.80871 / 1 | PASS 0.75358 / 1 | PASS 0.7484 / 1 |
| downtown3 | final_full | Real SE3 seed pair | PASS 0.80871 / 1.05 | PASS 0.75358 / 1.05 | PASS 0.7484 / 1.05 |
| downtown3 | final_full | Real Sim3 mean proxy | FAIL 1.1032 / 1.05 | PASS 1.0219 / 1.05 | PASS 1.0235 / 1.05 |
| downtown3 | final_full | Real Sim3 seed pair | FAIL 1.1032 / 1.1 | PASS 1.0219 / 1.1 | PASS 1.0235 / 1.1 |
| downtown3 | final_full | Real SE3 absolute cap | PASS 0.25478 / 0.32 | PASS 0.23741 / 0.32 | PASS 0.23578 / 0.32 |
| downtown3 | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| bonn_crowd | final_full | Real SE3 mean proxy | PASS 0.51617 / 1 | PASS 0.52315 / 1 | PASS 0.51914 / 1 |
| bonn_crowd | final_full | Real SE3 seed pair | PASS 0.51617 / 1.05 | PASS 0.52315 / 1.05 | PASS 0.51914 / 1.05 |
| bonn_crowd | final_full | Real Sim3 mean proxy | PASS 1.0147 / 1.05 | PASS 1.0242 / 1.05 | PASS 1.0208 / 1.05 |
| bonn_crowd | final_full | Real Sim3 seed pair | PASS 1.0147 / 1.1 | PASS 1.0242 / 1.1 | PASS 1.0208 / 1.1 |
| bonn_crowd | final_full | Real SE3 absolute cap | PASS 0.015768 / 0.024 | PASS 0.015981 / 0.024 | PASS 0.015859 / 0.024 |
| bonn_crowd | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| walking_xyz | final_full | Real SE3 mean proxy | PASS 0.55774 / 1 | PASS 0.55911 / 1 | PASS 0.5643 / 1 |
| walking_xyz | final_full | Real SE3 seed pair | PASS 0.55774 / 1.05 | PASS 0.55911 / 1.05 | PASS 0.5643 / 1.05 |
| walking_xyz | final_full | Real Sim3 mean proxy | PASS 1.006 / 1.05 | PASS 1.0064 / 1.05 | PASS 1.0072 / 1.05 |
| walking_xyz | final_full | Real Sim3 seed pair | PASS 1.006 / 1.1 | PASS 1.0064 / 1.1 | PASS 1.0072 / 1.1 |
| walking_xyz | final_full | Real SE3 absolute cap | PASS 0.012321 / 0.024 | PASS 0.012351 / 0.024 | PASS 0.012466 / 0.024 |
| walking_xyz | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| walking_halfsphere | final_full | Real SE3 mean proxy | PASS 0.94577 / 1 | PASS 0.97611 / 1 | PASS 0.9837 / 1 |
| walking_halfsphere | final_full | Real SE3 seed pair | PASS 0.94577 / 1.05 | PASS 0.97611 / 1.05 | PASS 0.9837 / 1.05 |
| walking_halfsphere | final_full | Real Sim3 mean proxy | PASS 0.99271 / 1.05 | PASS 0.98945 / 1.05 | PASS 0.99066 / 1.05 |
| walking_halfsphere | final_full | Real Sim3 seed pair | PASS 0.99271 / 1.1 | PASS 0.98945 / 1.1 | PASS 0.99066 / 1.1 |
| walking_halfsphere | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| downtown2 | final_full | Real SE3 mean proxy | PASS 0.77487 / 1 | PASS 0.78387 / 1 | PASS 0.78468 / 1 |
| downtown2 | final_full | Real SE3 seed pair | PASS 0.77487 / 1.05 | PASS 0.78387 / 1.05 | PASS 0.78468 / 1.05 |
| downtown2 | final_full | Real Sim3 mean proxy | PASS 0.6801 / 1.05 | PASS 0.74999 / 1.05 | PASS 0.75402 / 1.05 |
| downtown2 | final_full | Real Sim3 seed pair | PASS 0.6801 / 1.1 | PASS 0.74999 / 1.1 | PASS 0.75402 / 1.1 |
| downtown2 | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| downtown6 | final_full | Real SE3 mean proxy | PASS 0.42182 / 1 | PASS 0.43658 / 1 | PASS 0.43725 / 1 |
| downtown6 | final_full | Real SE3 seed pair | PASS 0.42182 / 1.05 | PASS 0.43658 / 1.05 | PASS 0.43725 / 1.05 |
| downtown6 | final_full | Real Sim3 mean proxy | PASS 0.66269 / 1.05 | PASS 0.66577 / 1.05 | PASS 0.65908 / 1.05 |
| downtown6 | final_full | Real Sim3 seed pair | PASS 0.66269 / 1.1 | PASS 0.66577 / 1.1 | PASS 0.65908 / 1.1 |
| downtown6 | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| downtown7 | final_full | Real SE3 mean proxy | PASS 0.70866 / 1 | PASS 0.77488 / 1 | PASS 0.76522 / 1 |
| downtown7 | final_full | Real SE3 seed pair | PASS 0.70866 / 1.05 | PASS 0.77488 / 1.05 | PASS 0.76522 / 1.05 |
| downtown7 | final_full | Real Sim3 mean proxy | PASS 0.32344 / 1.05 | PASS 0.31917 / 1.05 | PASS 0.31999 / 1.05 |
| downtown7 | final_full | Real Sim3 seed pair | PASS 0.32344 / 1.1 | PASS 0.31917 / 1.1 | PASS 0.31999 / 1.1 |
| downtown7 | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| sitting_static | final_full | Real SE3 mean proxy | PASS 0.37282 / 1 | PASS 0.37664 / 1 | PASS 0.37745 / 1 |
| sitting_static | final_full | Real SE3 seed pair | PASS 0.37282 / 1.05 | PASS 0.37664 / 1.05 | PASS 0.37745 / 1.05 |
| sitting_static | final_full | Real Sim3 mean proxy | PASS 0.99663 / 1.05 | PASS 0.99949 / 1.05 | PASS 1.0025 / 1.05 |
| sitting_static | final_full | Real Sim3 seed pair | PASS 0.99663 / 1.1 | PASS 0.99949 / 1.1 | PASS 1.0025 / 1.1 |
| sitting_static | final_full | Complete coverage and runtime contract | PASS 1 / [1, 1] | PASS 1 / [1, 1] | PASS 1 / [1, 1] |
| Day004 | final_full | VIPER SE3 seed pair | PASS 0.58278 / 1.05 | PASS 0.38927 / 1.05 | PASS 0.39208 / 1.05 |
| Night010 | final_full | VIPER internal disparity | FAIL 1.7599 / [0.85, 1.15] | FAIL 1.3727 / [0.85, 1.15] | FAIL 1.8789 / [0.85, 1.15] |
| Rain031 | final_full | VIPER SE3 seed pair | PASS 0.63076 / 1.05 | PASS 0.59063 / 1.05 | PASS 0.56109 / 1.05 |
| Snow034 | final_full | VIPER internal disparity | PASS 0.95388 / [0.85, 1.15] | PASS 0.96726 / [0.85, 1.15] | PASS 0.96691 / [0.85, 1.15] |
| Snow034 | final_full | VIPER SE3 seed pair | PASS 0.8088 / 1.05 | PASS 0.84464 / 1.05 | PASS 0.84396 / 1.05 |

## Runtime and evidence

The 39 new runs made 52,818 weighted online calls, 559 native Final calls and 182 weighted Final calls. Peak GPU use was 15,613 MiB. The local and remote CPU checks and all three RTX 3090 probes passed before the matrix.

0/13 matched Top50 and Soft GentleCap pairs had bitwise-equal causal poses on common timestamps. MATCHED_FRONTEND_AUDIT.csv includes raw differences and the corresponding PureNorm98 comparison with frozen B1b Norm98.

The output seal was verified before scoring. All 312 historical sequence/arm/stage rows were reproduced. The scoring directory contains RPE, three output stages, three support sets, coverage, and every individual gate.

The remote instance remains online under KEEP_REMOTE_ONLINE. POWER_POLICY_FINAL_CHECK.json carries the final idle and cleanup result. Stage B2 remains unstarted.
