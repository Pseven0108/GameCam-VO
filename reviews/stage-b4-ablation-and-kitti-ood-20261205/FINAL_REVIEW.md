# Stage B4 Component Ablation and KITTI Odometry

The experiment completed 39 fresh component-ablation runs and attempted 45 first-pass KITTI runs on a single RTX 3090. Of the KITTI runs, 27 produced full trajectories and 18 terminated with the frozen tracking-buffer overflow. Verified reuse fills the 135-cell ablation matrix. The master table retains all 34 sequence entries.

Across the 3 KITTI sequences with full three-seed common support, arithmetic mean SE3 ATE was 28.50427 m for v7 and 25.99664 m for FF. The Sim3 means were 2.94445 and 3.14393 m, respectively. The geometric mean v7/FF ratios across 32 fully comparable sequences were 0.78357 for SE3 and 0.91501 for Sim3.

## Protocol

The three KITTI methods retain their frozen Stage 2C and Stage B2-v7 implementations. The v7 code is byte-identical to commit \`2b56a24893f8d4c0231c83a73713ddf15ed2ee81\` and the admitted Stage B3 runtime. Every comparison uses the same frames at seeds 43, 44 and 45. The two waves have independent pre-GT seals.

KITTI inputs are the official rectified left-colour image_2 frames and timestamps from bounded HTTP ranges. The inherited YouTube tracking configuration uses a 192 × 640 grid, stride 1 and gamma_depth 0.01. The post-seal evaluator multiplies each left-grayscale camera pose by the inverse of the exact cam0→cam2 transform. The translation comes from the matrix solve with P2 intrinsics and is recorded with the reconstruction check. [KITTI Odometry benchmark](https://www.cvlibs.net/datasets/kitti/eval_odometry.php)

The tables use final_full jointly supported by all methods in their wave. Within each row the standard deviation is the sample standard deviation over the three seeds. The RPE entries use raw relative errors at one and fifteen input-frame intervals. The per-support CSV also retains the aligned metrics for the three trajectory stages. Successful partial comparisons are available in the per-support metrics. Three-seed means require complete support at every seed.

## Table 1 — Nine-arm component ablation

FF is M3D_FocalFix. SafeP1 is R2v4_M3D_SafeP1_Free12Gauge. B1e precedes the causal gate. B2-v4 uses the causal gate and the two-corner strength field. B2-v6a uses the short unit field with the fixed log deadzone. The three direct removals start from v7. BIT_IDENTICAL_ABLATION_REUSE.json gives per-seed evidence for equivalent assignments.

| Sequence | Arm | ATE units | SE3 ATE | Sim3 ATE | SE3 / v7 | Sim3 / v7 | Night final/pre disparity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| downtown5 | FF | m | 0.75064 ± 0.00108 | 0.25955 ± 0.00015 | 1.04026 | 1.03943 | — |
| downtown5 | SafeP1 | m | 0.64951 ± 0.00183 | 0.23892 ± 0.00111 | 0.90010 | 0.95682 | — |
| downtown5 | B1e | m | 1.06889 ± 0.00102 | 0.24912 ± 0.00003 | 1.48129 | 0.99768 | — |
| downtown5 | B2-v4 | m | 0.72159 ± 0.00094 | 0.24970 ± 0.00019 | 1.00000 | 1.00000 | — |
| downtown5 | B2-v6a | m | 0.72159 ± 0.00094 | 0.24970 ± 0.00019 | 1.00000 | 1.00000 | — |
| downtown5 | v7 | m | 0.72159 ± 0.00094 | 0.24970 ± 0.00019 | 1.00000 | 1.00000 | — |
| downtown5 | Abl_NoDeadzone | m | 0.76422 ± 0.00179 | 0.24992 ± 0.00041 | 1.05909 | 1.00086 | — |
| downtown5 | Abl_NoBudgetComp | m | 0.78771 ± 0.00020 | 0.24623 ± 0.00045 | 1.09163 | 0.98610 | — |
| downtown5 | Abl_NoTop25Consensus | m | 0.72105 ± 0.00417 | 0.24943 ± 0.00125 | 0.99925 | 0.99891 | — |
| downtown7 | FF | m | 0.72324 ± 0.01085 | 0.16785 ± 0.00702 | 1.19896 | 3.15829 | — |
| downtown7 | SafeP1 | m | 0.81796 ± 0.00478 | 0.05322 ± 0.00063 | 1.35599 | 1.00147 | — |
| downtown7 | B1e | m | 0.55717 ± 0.00187 | 0.05327 ± 0.00008 | 0.92367 | 1.00231 | — |
| downtown7 | B2-v4 | m | 0.60322 ± 0.00363 | 0.05314 ± 0.00010 | 1.00000 | 1.00000 | — |
| downtown7 | B2-v6a | m | 0.60322 ± 0.00363 | 0.05314 ± 0.00010 | 1.00000 | 1.00000 | — |
| downtown7 | v7 | m | 0.60322 ± 0.00363 | 0.05314 ± 0.00010 | 1.00000 | 1.00000 | — |
| downtown7 | Abl_NoDeadzone | m | 0.72660 ± 0.00119 | 0.05320 ± 0.00026 | 1.20454 | 1.00112 | — |
| downtown7 | Abl_NoBudgetComp | m | 0.60006 ± 0.00082 | 0.05316 ± 0.00016 | 0.99477 | 1.00030 | — |
| downtown7 | Abl_NoTop25Consensus | m | 0.60280 ± 0.00180 | 0.05312 ± 0.00020 | 0.99931 | 0.99962 | — |
| walking_halfsphere | FF | m | 0.01980 ± 0.00035 | 0.01567 ± 0.00005 | 1.04066 | 1.00738 | — |
| walking_halfsphere | SafeP1 | m | 0.02702 ± 0.00016 | 0.01550 ± 0.00002 | 1.41990 | 0.99623 | — |
| walking_halfsphere | B1e | m | 0.01863 ± 0.00025 | 0.01555 ± 0.00006 | 0.97925 | 0.99982 | — |
| walking_halfsphere | B2-v4 | m | 0.01901 ± 0.00017 | 0.01555 ± 0.00001 | 0.99938 | 0.99968 | — |
| walking_halfsphere | B2-v6a | m | 0.01903 ± 0.00099 | 0.01555 ± 0.00003 | 1.00000 | 1.00000 | — |
| walking_halfsphere | v7 | m | 0.01903 ± 0.00099 | 0.01555 ± 0.00003 | 1.00000 | 1.00000 | — |
| walking_halfsphere | Abl_NoDeadzone | m | 0.02148 ± 0.00004 | 0.01554 ± 0.00003 | 1.12903 | 0.99922 | — |
| walking_halfsphere | Abl_NoBudgetComp | m | 0.01875 ± 0.00003 | 0.01555 ± 0.00002 | 0.98544 | 0.99938 | — |
| walking_halfsphere | Abl_NoTop25Consensus | m | 0.01884 ± 0.00046 | 0.01552 ± 0.00002 | 0.99047 | 0.99789 | — |
| bonn_balloon | FF | m | 0.02773 ± 0.00055 | 0.02647 ± 0.00004 | 1.01267 | 1.01147 | — |
| bonn_balloon | SafeP1 | m | 0.02753 ± 0.00008 | 0.02606 ± 0.00014 | 1.00551 | 0.99577 | — |
| bonn_balloon | B1e | m | 0.02771 ± 0.00081 | 0.02612 ± 0.00010 | 1.01213 | 0.99799 | — |
| bonn_balloon | B2-v4 | m | 0.02780 ± 0.00048 | 0.02621 ± 0.00009 | 1.01515 | 1.00132 | — |
| bonn_balloon | B2-v6a | m | 0.02775 ± 0.00103 | 0.02613 ± 0.00016 | 1.01325 | 0.99836 | — |
| bonn_balloon | v7 | m | 0.02738 ± 0.00006 | 0.02617 ± 0.00003 | 1.00000 | 1.00000 | — |
| bonn_balloon | Abl_NoDeadzone | m | 0.02738 ± 0.00006 | 0.02617 ± 0.00003 | 1.00000 | 1.00000 | — |
| bonn_balloon | Abl_NoBudgetComp | m | 0.02738 ± 0.00006 | 0.02617 ± 0.00003 | 1.00000 | 1.00000 | — |
| bonn_balloon | Abl_NoTop25Consensus | m | 0.02774 ± 0.00002 | 0.02619 ± 0.00003 | 1.01315 | 1.00050 | — |
| train_010_00245-00308 | FF | game_units | 34.86216 ± 0.16594 | 18.83919 ± 4.00180 | 1.04200 | 0.80599 | 4.31697 ± 1.14819 |
| train_010_00245-00308 | SafeP1 | game_units | 34.19271 ± 0.44383 | 22.06790 ± 6.30872 | 1.02199 | 0.94412 | 0.96168 ± 0.06504 |
| train_010_00245-00308 | B1e | game_units | 34.51971 ± 0.12480 | 20.07019 ± 2.31322 | 1.03177 | 0.85865 | 1.03980 ± 0.16248 |
| train_010_00245-00308 | B2-v4 | game_units | 33.45691 ± 0.90343 | 23.37405 ± 4.07174 | 1.00000 | 1.00000 | 0.96273 ± 0.04535 |
| train_010_00245-00308 | B2-v6a | game_units | 33.45691 ± 0.90343 | 23.37405 ± 4.07174 | 1.00000 | 1.00000 | 0.96273 ± 0.04535 |
| train_010_00245-00308 | v7 | game_units | 33.45691 ± 0.90343 | 23.37405 ± 4.07174 | 1.00000 | 1.00000 | 0.96273 ± 0.04535 |
| train_010_00245-00308 | Abl_NoDeadzone | game_units | 34.11230 ± 0.27838 | 27.41316 ± 2.22730 | 1.01959 | 1.17280 | 0.95519 ± 0.02334 |
| train_010_00245-00308 | Abl_NoBudgetComp | game_units | 34.66856 ± 0.21003 | 30.18594 ± 3.73726 | 1.03622 | 1.29143 | 1.07449 ± 0.03237 |
| train_010_00245-00308 | Abl_NoTop25Consensus | game_units | 34.12976 ± 0.23961 | 25.64460 ± 3.26941 | 1.02011 | 1.09714 | 0.96474 ± 0.01567 |

### Five-sequence geometric mean ratios

| Arm | SE3 / FF | Sim3 / FF | SE3 / v7 | Sim3 / v7 |
| --- | --- | --- | --- | --- |
| FF | 1.00000 | 1.00000 | 1.06492 | 1.21939 |
| SafeP1 | 1.05393 | 0.80253 | 1.12235 | 0.97860 |
| B1e | 1.00428 | 0.79511 | 1.06948 | 0.96955 |
| B2-v4 | 0.94175 | 0.82024 | 1.00289 | 1.00020 |
| B2-v6a | 0.94151 | 0.81981 | 1.00264 | 0.99967 |
| v7 | 0.93903 | 0.82008 | 1.00000 | 1.00000 |
| Abl_NoDeadzone | 1.01405 | 0.84685 | 1.07988 | 1.03264 |
| Abl_NoBudgetComp | 0.95864 | 0.86065 | 1.02088 | 1.04947 |
| Abl_NoTop25Consensus | 0.94317 | 0.83491 | 1.00440 | 1.01809 |

The direct removals test one mechanism at a time. Each per-sequence and per-seed result is retained, including cases where the removal yields lower ATE.

## Table 2 — KITTI Odometry held-out generalization

In the failed attempts, the frozen YouTube tracking buffer reached 500 slots. FactorGraph.rm_keyframe then indexed slot 500 in an array with indices 0 through 499. The original failure triggered continuation of the pending first attempts under the sealed configuration. KITTI_RUN_STATUS.csv records every outcome. The camera and model parameters remain the same across the 45 attempts.

Aggregate rows use the 3 sequences with three seeds and three valid method trajectories per seed. Those sequences are kitti_03, kitti_04, kitti_07.

| Sequence or aggregate | Arm | Complete | Common | SE3 (m) | Sim3 (m) | Sim3 scale | Raw RPE-1 (m / °) | Raw RPE-15 (m / °) | FPS | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kitti_03 | FF | 3/3 | 3/3 | 30.62073 ± 0.02832 | 2.88782 ± 0.02474 | 1.21880 ± 0.00027 | 0.14262 ± 0.00090 / 0.06086 ± 0.02513 | 2.11931 ± 0.00499 / 0.11419 ± 0.01076 | 3.75 | 8409 |
| kitti_03 | SafeP1 | 3/3 | 3/3 | 29.78604 ± 0.02918 | 2.71815 ± 0.02567 | 1.21164 ± 0.00027 | 0.13805 ± 0.00039 / 0.04640 ± 0.00012 | 2.05684 ± 0.00454 / 0.10928 ± 0.00359 | 3.77 | 8381 |
| kitti_03 | v7 | 3/3 | 3/3 | 37.66160 ± 0.05717 | 2.91602 ± 0.03257 | 1.28389 ± 0.00058 | 0.17095 ± 0.00042 / 0.04643 ± 0.00014 | 2.55451 ± 0.00635 / 0.10905 ± 0.00307 | 2.76 | 8587 |
| kitti_04 | FF | 3/3 | 3/3 | 35.48893 ± 0.12190 | 2.37303 ± 0.01620 | 1.45590 ± 0.00228 | 0.48651 ± 0.00074 / 0.03324 ± 0.00071 | 7.23227 ± 0.01632 / 0.15588 ± 0.00053 | 2.57 | 8089 |
| kitti_04 | SafeP1 | 3/3 | 3/3 | 34.53445 ± 0.12248 | 2.25665 ± 0.02310 | 1.43831 ± 0.00223 | 0.46864 ± 0.00099 / 0.03277 ± 0.00002 | 6.98521 ± 0.01690 / 0.15344 ± 0.00115 | 2.59 | 7971 |
| kitti_04 | v7 | 3/3 | 3/3 | 37.53649 ± 0.16334 | 2.17560 ± 0.08977 | 1.49562 ± 0.00315 | 0.50247 ± 0.00167 / 0.03255 ± 0.00002 | 7.50782 ± 0.02707 / 0.14535 ± 0.00407 | 1.92 | 8251 |
| kitti_06 | FF | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| kitti_06 | SafeP1 | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| kitti_06 | v7 | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| kitti_07 | FF | 3/3 | 3/3 | 11.88026 ± 0.00275 | 4.17094 ± 0.00467 | 1.13878 ± 0.00006 | 0.08385 ± 0.00003 / 0.03443 ± 0.00002 | 1.25625 ± 0.00041 / 0.19604 ± 0.00008 | 3.51 | 8369 |
| kitti_07 | SafeP1 | 3/3 | 3/3 | 11.60366 ± 0.00209 | 4.16152 ± 0.00368 | 1.13464 ± 0.00001 | 0.08154 ± 0.00005 / 0.03475 ± 0.00036 | 1.22098 ± 0.00014 / 0.19640 ± 0.00015 | 3.54 | 8479 |
| kitti_07 | v7 | 3/3 | 3/3 | 10.31472 ± 0.00218 | 3.74174 ± 0.00243 | 1.11767 ± 0.00004 | 0.07229 ± 0.00002 / 0.03467 ± 0.00002 | 1.08136 ± 0.00032 / 0.19653 ± 0.00010 | 2.54 | 8465 |
| kitti_10 | FF | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| kitti_10 | SafeP1 | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| kitti_10 | v7 | 0/3 | 0/3 | — | — | — | — / — | — / — | — | — |
| KITTI-5 arithmetic mean | FF | 3/5 sequences | 3 | 25.99664 | 3.14393 | 1.27116 | 0.23766 / 0.04285 | 3.53594 / 0.15537 | 3.28 | 8409 |
| KITTI-5 arithmetic mean | SafeP1 | 3/5 sequences | 3 | 25.30805 | 3.04544 | 1.26153 | 0.22941 / 0.03797 | 3.42101 / 0.15304 | 3.30 | 8479 |
| KITTI-5 arithmetic mean | v7 | 3/5 sequences | 3 | 28.50427 | 2.94445 | 1.29906 | 0.24857 / 0.03788 | 3.71456 / 0.15031 | 2.41 | 8587 |
| KITTI-5 geometric mean | FF | 3/5 sequences | 3 | 23.45910 | 3.05752 | 1.26425 | 0.17986 / 0.04115 | 2.68029 / 0.15168 | 3.28 | 8409 |
| KITTI-5 geometric mean | SafeP1 | 3/5 sequences | 3 | 22.85354 | 2.94440 | 1.25515 | 0.17408 / 0.03752 | 2.59834 / 0.14878 | 3.30 | 8479 |
| KITTI-5 geometric mean | v7 | 3/5 sequences | 3 | 24.43074 | 2.87396 | 1.28990 | 0.18381 / 0.03742 | 2.74745 / 0.14605 | 2.41 | 8587 |

## Table 3 — KITTI v7 simplex and gauge

| Sequence | Complete seeds | ρ | z90 (m) | w conflict | w short | w long | Pass-1 γ | Log deadzone | s t25 | s cs | Applied scale | Gate ms/BA | Skipped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| kitti_03 | 3/3 | 0.063978 | 27.906 | 1 | 0 | 0 | 0.01 | 0.025 | 1.0104 | 1.0069 | 1 | 0.39742 | 3/3 |
| kitti_04 | 3/3 | 0.1233 | 30.984 | 1 | 0 | 0 | 0.01 | 0.025 | 1.056 | 1.0155 | 1.056 | 0.40001 | 0/3 |
| kitti_06 | 0/3 | — | — | — | — | — | — | — | — | — | — | — | — |
| kitti_07 | 3/3 | 0.046095 | 25.334 | 0.015232 | 0 | 0.98477 | 0.014014 | 0.025 | 1.0054 | 1.0034 | 1 | 0.35907 | 3/3 |
| kitti_10 | 0/3 | — | — | — | — | — | — | — | — | — | — | — | — |

## Table 4 — Five-benchmark, 34-sequence master table

VIPER rows retain game units. The combined geometric mean summarizes per-sequence ratios to FF over the scored subset. Incomplete KITTI entries remain visible in the table.

| Benchmark | Sequence | Units | Common seeds | SE3 FF / SafeP1 / v7 | Sim3 FF / SafeP1 / v7 | SE3 winner | Sim3 winner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bonn-9 | bonn_balloon | m | 3 | 0.02773 / 0.02753 / 0.02738 | 0.02647 / 0.02606 / 0.02617 | v7 | SafeP1 |
| Bonn-9 | bonn_balloon2 | m | 3 | 0.02481 / 0.02546 / 0.02535 | 0.02475 / 0.02502 / 0.02501 | FF | FF |
| Bonn-9 | bonn_crowd | m | 3 | 0.03159 / 0.01565 / 0.01589 | 0.01307 / 0.01312 / 0.01322 | SafeP1 | FF |
| Bonn-9 | bonn_crowd2 | m | 3 | 0.02519 / 0.02121 / 0.02091 | 0.02125 / 0.02104 / 0.02085 | v7 | v7 |
| Bonn-9 | bonn_crowd3 | m | 3 | 0.01742 / 0.01745 / 0.01742 | 0.01736 / 0.01745 / 0.01741 | FF | FF |
| Bonn-9 | bonn_person_tracking | m | 3 | 0.04192 / 0.04829 / 0.04723 | 0.03401 / 0.03683 / 0.03670 | FF | FF |
| Bonn-9 | bonn_person_tracking2 | m | 3 | 0.03689 / 0.03071 / 0.03071 | 0.02940 / 0.03021 / 0.03032 | SafeP1 | FF |
| Bonn-9 | bonn_moving_no_box | m | 3 | 0.01711 / 0.01608 / 0.01625 | 0.01611 / 0.01577 / 0.01577 | SafeP1 | v7 |
| Bonn-9 | bonn_moving_no_box2 | m | 3 | 0.07515 / 0.02879 / 0.02820 | 0.02307 / 0.02431 / 0.02430 | v7 | FF |
| TUM-9 | sitting_static | m | 3 | 0.01294 / 0.00488 / 0.00490 | 0.00477 / 0.00476 / 0.00477 | SafeP1 | SafeP1 |
| TUM-9 | sitting_xyz | m | 3 | 0.00908 / 0.01062 / 0.00893 | 0.00846 / 0.00850 / 0.00845 | v7 | v7 |
| TUM-9 | sitting_rpy | m | 3 | 0.02157 / 0.02143 / 0.02203 | 0.02114 / 0.02097 / 0.02099 | SafeP1 | SafeP1 |
| TUM-9 | sitting_halfsphere | m | 3 | 0.03974 / 0.03144 / 0.02989 | 0.01367 / 0.01388 / 0.01387 | v7 | FF |
| TUM-9 | walking_static | m | 3 | 0.00615 / 0.00476 / 0.00510 | 0.00470 / 0.00476 / 0.00473 | SafeP1 | FF |
| TUM-9 | walking_xyz | m | 3 | 0.02135 / 0.01557 / 0.01239 | 0.01215 / 0.01212 / 0.01221 | v7 | SafeP1 |
| TUM-9 | walking_halfsphere | m | 3 | 0.01980 / 0.02702 / 0.01903 | 0.01567 / 0.01550 / 0.01555 | v7 | SafeP1 |
| TUM-9 | walking_rpy | m | 3 | 0.03863 / 0.03489 / 0.03263 | 0.03309 / 0.03235 / 0.03166 | v7 | v7 |
| TUM-9 | fr2_desk_with_person | m | 3 | 0.14171 / 0.16687 / 0.15957 | 0.01162 / 0.01144 / 0.01163 | FF | SafeP1 |
| DROID-W Outdoor-7 | downtown1 | m | 3 | 0.48430 / 0.41911 / 0.38178 | 0.14784 / 0.11142 / 0.10896 | v7 | v7 |
| DROID-W Outdoor-7 | downtown2 | m | 3 | 0.59683 / 0.71207 / 0.57960 | 0.24006 / 0.19294 / 0.18922 | v7 | v7 |
| DROID-W Outdoor-7 | downtown3 | m | 3 | 0.31951 / 0.27377 / 0.27515 | 0.12913 / 0.13121 / 0.11840 | SafeP1 | v7 |
| DROID-W Outdoor-7 | downtown4 | m | 3 | 0.31939 / 0.24848 / 0.28284 | 0.30317 / 0.23770 / 0.28044 | SafeP1 | SafeP1 |
| DROID-W Outdoor-7 | downtown5 | m | 3 | 0.75064 / 0.64951 / 0.72159 | 0.25955 / 0.23892 / 0.24970 | SafeP1 | SafeP1 |
| DROID-W Outdoor-7 | downtown6 | m | 3 | 1.19409 / 0.73444 / 0.67150 | 0.52856 / 0.37987 / 0.35867 | v7 | v7 |
| DROID-W Outdoor-7 | downtown7 | m | 3 | 0.72324 / 0.81796 / 0.60322 | 0.16785 / 0.05322 / 0.05314 | v7 | v7 |
| VIPER-4 | train_004_01658-01721 | game_units | 3 | 1.67981 / 0.47108 / 0.45490 | 0.59249 / 0.33381 / 0.27570 | v7 | v7 |
| VIPER-4 | train_010_00245-00308 | game_units | 3 | 34.86216 / 34.19271 / 33.45691 | 18.83919 / 22.06790 / 23.37405 | v7 | FF |
| VIPER-4 | train_031_00042-00105 | game_units | 3 | 4.37024 / 2.07209 / 1.76915 | 1.23714 / 1.15264 / 1.42446 | v7 | SafeP1 |
| VIPER-4 | train_034_00956-01019 | game_units | 3 | 2.52042 / 1.77756 / 1.85243 | 0.02443 / 0.02426 / 0.02298 | SafeP1 | v7 |
| KITTI-5 | kitti_03 | m | 3 | 30.62073 / 29.78604 / 37.66160 | 2.88782 / 2.71815 / 2.91602 | SafeP1 | SafeP1 |
| KITTI-5 | kitti_04 | m | 3 | 35.48893 / 34.53445 / 37.53649 | 2.37303 / 2.25665 / 2.17560 | SafeP1 | v7 |
| KITTI-5 | kitti_06 | m | 0 | — / — / — | — / — / — | N/A | N/A |
| KITTI-5 | kitti_07 | m | 3 | 11.88026 / 11.60366 / 10.31472 | 4.17094 / 4.16152 / 3.74174 | v7 | v7 |
| KITTI-5 | kitti_10 | m | 0 | — / — / — | — / — / — | N/A | N/A |

### Geometric means and strict wins by benchmark

| Benchmark | Units | Scored sequences | SE3 geometric mean FF / SafeP1 / v7 | Sim3 geometric mean FF / SafeP1 / v7 | SE3 wins | Sim3 wins |
| --- | --- | --- | --- | --- | --- | --- |
| Bonn-9 | m | 9/9 | 0.02988 / 0.02414 / 0.02403 | 0.02193 / 0.02226 / 0.02226 | 3 / 3 / 3 | 6 / 1 / 2 |
| TUM-9 | m | 9/9 | 0.02242 / 0.01949 / 0.01781 | 0.01167 / 0.01163 / 0.01162 | 1 / 3 / 5 | 2 / 5 / 2 |
| DROID-W Outdoor-7 | m | 7/7 | 0.56820 / 0.50099 / 0.46957 | 0.22796 / 0.16435 / 0.16449 | 0 / 3 / 4 | 0 / 2 / 5 |
| VIPER-4 | game_units | 4/4 | 5.03962 / 2.77533 / 2.65752 | 0.76215 / 0.67367 / 0.67772 | 0 / 1 / 3 | 1 / 1 / 2 |
| KITTI-5 | m | 3/5 | 23.45910 / 22.85354 / 24.43074 | 3.05752 / 2.94440 / 2.87396 | 0 / 2 / 1 | 0 / 1 / 2 |
| All-34 | dimensionless ratio to FF | 32/34 | 1.00000 / 0.81556 / 0.78357 | 1.00000 / 0.91633 / 0.91501 | 4 / 12 / 16 | 9 / 10 / 13 |

## Integrity and storage

The per-wave seals cover the verified three-stage pose deliveries and the terminal failure logs. The experiment kept compact lossless pose and low-resolution map projections alongside original video digests. KITTI pose coordinates and the complete GT inventory remain local.

The remote compute scratch was removed after scoring and integrity verification. The 3090 remained reachable with 0 MiB in POWER_POLICY_FINAL_CHECK.json.
