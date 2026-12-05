# Stage B3 Frozen Held-Out Generalization

The RTX 3090 completed 117 held-out runs across 13 sequences, three methods and seeds 43, 44 and 45. The 29-sequence master table also uses 144 sealed historical runs.

The held-out 13-sequence mean final SE3 ATE was 0.03417 m for v7, 0.03811 m for M3D_FocalFix and 0.03523 m for SafeP1. The corresponding Sim3 means were 0.02013 m, 0.01989 m and 0.02019 m.

The 29-sequence geometric mean ratios of v7 to FF were 0.7608 for SE3 and 0.9125 for Sim3. Stage 2C ratio diagnostics on joint final support passed 91 of 104 checks.

## Protocol

FF is M3D_FocalFix. SafeP1 is R2v4_M3D_SafeP1_Free12Gauge. v7 is ArmB2v7_ShortUnitGauge_Consensus. Both reference arms use the sealed Stage 2C implementation. All three arms receive the same RGB support and official calibration at each held-out sequence and seed.

The user-authorized bonn_crowd3 adapter inherits the frozen official bonn_dynamic.yaml. It sets the sequence name and input/output paths. Its camera model and scientific tracking settings equal the eight preconfigured Bonn scenes. Bonn-9 matches the sequence membership of FLoTS-SLAM Table II. Bonn-8 matches the DROID-W config set. Both are computed from the same matrix. [DROID-W official Bonn configuration](https://github.com/MoyangLi00/DROID-W#bonn-dynamic-dataset) · [FLoTS-SLAM Table II](https://arxiv.org/html/2610.23496v1#S4.T2)

Freiburg 2 desk-with-person uses its official 520.9/521.0 focal lengths, principal point 325.1/249.7, five distortion coefficients and 240 × 320 output. HELD_OUT_PROTOCOL.json records both original YAML and deployed YAML SHA256 values, with exact equality after normalizing line endings.

The GT-free loader used RGB and depth timestamps at the native 0.08 s tolerance and 60 Hz throttle. The finite reference poses were opened locally after each independent prediction seal. The frozen score functions associate reference observations to the sealed RGB frames and reuse the native Bonn transform. The public inventory contains input metadata. The full inventory and original reference poses are stored locally. The protected pose arrays and low-resolution map arrays were retained bit-for-bit alongside original video-file digests.

Main tables use final_full and the intersection of all three methods. Each sequence is summarized with an equal-weight mean and sample standard deviation over the three seeds. Group means give every sequence equal weight. Aggregate v7/reference columns summarize the per-sequence ratios with the stated arithmetic or geometric mean. In-dev rows retain their sealed historical protocol and scores.

## Table 1 — Bonn-9 and Bonn-8

### SE3 ATE

| Sequence or aggregate | Split / N | FF (m) | SafeP1 (m) | v7 (m) | v7 / FF | v7 / SafeP1 |
| --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | in dev | 0.02773 ± 0.00055 (2.773 ± 0.055 cm) | 0.02753 ± 0.00008 (2.753 ± 0.008 cm) | 0.02738 ± 0.00006 (2.738 ± 0.006 cm) | 0.9875 | 0.9945 |
| bonn_balloon2 | held out | 0.02481 ± 0.00005 (2.481 ± 0.005 cm) | 0.02546 ± 0.00004 (2.546 ± 0.004 cm) | 0.02535 ± 0.00004 (2.535 ± 0.004 cm) | 1.0217 | 0.9958 |
| bonn_crowd | in dev | 0.03159 ± 0.00186 (3.159 ± 0.186 cm) | 0.01565 ± 0.00026 (1.565 ± 0.026 cm) | 0.01589 ± 0.00030 (1.589 ± 0.030 cm) | 0.5028 | 1.0152 |
| bonn_crowd2 | held out | 0.02519 ± 0.00464 (2.519 ± 0.464 cm) | 0.02121 ± 0.00053 (2.121 ± 0.053 cm) | 0.02091 ± 0.00030 (2.091 ± 0.030 cm) | 0.8302 | 0.9862 |
| bonn_crowd3 | held out | 0.01742 ± 0.00036 (1.742 ± 0.036 cm) | 0.01745 ± 0.00039 (1.745 ± 0.039 cm) | 0.01742 ± 0.00037 (1.742 ± 0.037 cm) | 1.0001 | 0.9985 |
| bonn_person_tracking | held out | 0.04192 ± 0.00360 (4.192 ± 0.360 cm) | 0.04829 ± 0.00012 (4.829 ± 0.012 cm) | 0.04723 ± 0.00002 (4.723 ± 0.002 cm) | 1.1267 | 0.9781 |
| bonn_person_tracking2 | held out | 0.03689 ± 0.00300 (3.689 ± 0.300 cm) | 0.03071 ± 0.00008 (3.071 ± 0.008 cm) | 0.03071 ± 0.00016 (3.071 ± 0.016 cm) | 0.8325 | 1.0002 |
| bonn_moving_no_box | held out | 0.01711 ± 0.00120 (1.711 ± 0.120 cm) | 0.01608 ± 0.00019 (1.608 ± 0.019 cm) | 0.01625 ± 0.00021 (1.625 ± 0.021 cm) | 0.9498 | 1.0104 |
| bonn_moving_no_box2 | held out | 0.07515 ± 0.00114 (7.515 ± 0.114 cm) | 0.02879 ± 0.00002 (2.879 ± 0.002 cm) | 0.02820 ± 0.00002 (2.820 ± 0.002 cm) | 0.3752 | 0.9796 |
| Bonn-9 arithmetic mean | 9 | 0.03309 (3.309 cm) | 0.02568 (2.568 cm) | 0.02548 (2.548 cm) | 0.8474 | 0.9954 |
| Bonn-9 geometric mean | 9 | 0.02988 (2.988 cm) | 0.02414 (2.414 cm) | 0.02403 (2.403 cm) | 0.8043 | 0.9953 |
| Bonn-8 arithmetic mean | 8 | 0.03505 (3.505 cm) | 0.02671 (2.671 cm) | 0.02649 (2.649 cm) | 0.8283 | 0.9950 |
| Bonn-8 geometric mean | 8 | 0.03196 (3.196 cm) | 0.02514 (2.514 cm) | 0.02501 (2.501 cm) | 0.7827 | 0.9949 |

### Sim3 ATE

| Sequence or aggregate | Split / N | FF (m) | SafeP1 (m) | v7 (m) | v7 / FF | v7 / SafeP1 |
| --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | in dev | 0.02647 ± 0.00004 (2.647 ± 0.004 cm) | 0.02606 ± 0.00014 (2.606 ± 0.014 cm) | 0.02617 ± 0.00003 (2.617 ± 0.003 cm) | 0.9887 | 1.0042 |
| bonn_balloon2 | held out | 0.02475 ± 0.00005 (2.475 ± 0.005 cm) | 0.02502 ± 0.00006 (2.502 ± 0.006 cm) | 0.02501 ± 0.00002 (2.501 ± 0.002 cm) | 1.0104 | 0.9996 |
| bonn_crowd | in dev | 0.01307 ± 0.00018 (1.307 ± 0.018 cm) | 0.01312 ± 0.00019 (1.312 ± 0.019 cm) | 0.01322 ± 0.00013 (1.322 ± 0.013 cm) | 1.0113 | 1.0080 |
| bonn_crowd2 | held out | 0.02125 ± 0.00152 (2.125 ± 0.152 cm) | 0.02104 ± 0.00048 (2.104 ± 0.048 cm) | 0.02085 ± 0.00024 (2.085 ± 0.024 cm) | 0.9811 | 0.9911 |
| bonn_crowd3 | held out | 0.01736 ± 0.00035 (1.736 ± 0.035 cm) | 0.01745 ± 0.00039 (1.745 ± 0.039 cm) | 0.01741 ± 0.00036 (1.741 ± 0.036 cm) | 1.0031 | 0.9979 |
| bonn_person_tracking | held out | 0.03401 ± 0.00017 (3.401 ± 0.017 cm) | 0.03683 ± 0.00021 (3.683 ± 0.021 cm) | 0.03670 ± 0.00044 (3.670 ± 0.044 cm) | 1.0790 | 0.9963 |
| bonn_person_tracking2 | held out | 0.02940 ± 0.00014 (2.940 ± 0.014 cm) | 0.03021 ± 0.00015 (3.021 ± 0.015 cm) | 0.03032 ± 0.00022 (3.032 ± 0.022 cm) | 1.0315 | 1.0037 |
| bonn_moving_no_box | held out | 0.01611 ± 0.00023 (1.611 ± 0.023 cm) | 0.01577 ± 0.00018 (1.577 ± 0.018 cm) | 0.01577 ± 0.00020 (1.577 ± 0.020 cm) | 0.9788 | 0.9999 |
| bonn_moving_no_box2 | held out | 0.02307 ± 0.00009 (2.307 ± 0.009 cm) | 0.02431 ± 0.00002 (2.431 ± 0.002 cm) | 0.02430 ± 0.00004 (2.430 ± 0.004 cm) | 1.0536 | 0.9997 |
| Bonn-9 arithmetic mean | 9 | 0.02283 (2.283 cm) | 0.02331 (2.331 cm) | 0.02331 (2.331 cm) | 1.0153 | 1.0001 |
| Bonn-9 geometric mean | 9 | 0.02193 (2.193 cm) | 0.02226 (2.226 cm) | 0.02226 (2.226 cm) | 1.0148 | 1.0000 |
| Bonn-8 arithmetic mean | 8 | 0.02352 (2.352 cm) | 0.02405 (2.405 cm) | 0.02404 (2.404 cm) | 1.0168 | 1.0003 |
| Bonn-8 geometric mean | 8 | 0.02258 (2.258 cm) | 0.02294 (2.294 cm) | 0.02295 (2.295 cm) | 1.0162 | 1.0003 |

## Table 2 — TUM-9

### SE3 ATE

| Sequence or aggregate | Split / N | FF (m) | SafeP1 (m) | v7 (m) | v7 / FF | v7 / SafeP1 |
| --- | --- | --- | --- | --- | --- | --- |
| sitting_static | in dev | 0.01294 ± 0.00021 (1.294 ± 0.021 cm) | 0.00488 ± 0.00000 (0.488 ± 0.000 cm) | 0.00490 ± 0.00000 (0.490 ± 0.000 cm) | 0.3789 | 1.0055 |
| sitting_xyz | held out | 0.00908 ± 0.00004 (0.908 ± 0.004 cm) | 0.01062 ± 0.00001 (1.062 ± 0.001 cm) | 0.00893 ± 0.00004 (0.893 ± 0.004 cm) | 0.9839 | 0.8415 |
| sitting_rpy | held out | 0.02157 ± 0.00003 (2.157 ± 0.003 cm) | 0.02143 ± 0.00001 (2.143 ± 0.001 cm) | 0.02203 ± 0.00001 (2.203 ± 0.001 cm) | 1.0213 | 1.0278 |
| sitting_halfsphere | held out | 0.03974 ± 0.00023 (3.974 ± 0.023 cm) | 0.03144 ± 0.00010 (3.144 ± 0.010 cm) | 0.02989 ± 0.00019 (2.989 ± 0.019 cm) | 0.7521 | 0.9506 |
| walking_static | held out | 0.00615 ± 0.00126 (0.615 ± 0.126 cm) | 0.00476 ± 0.00002 (0.476 ± 0.002 cm) | 0.00510 ± 0.00011 (0.510 ± 0.011 cm) | 0.8296 | 1.0721 |
| walking_xyz | in dev | 0.02135 ± 0.00306 (2.135 ± 0.306 cm) | 0.01557 ± 0.00009 (1.557 ± 0.009 cm) | 0.01239 ± 0.00005 (1.239 ± 0.005 cm) | 0.5801 | 0.7957 |
| walking_halfsphere | in dev | 0.01980 ± 0.00035 (1.980 ± 0.035 cm) | 0.02702 ± 0.00016 (2.702 ± 0.016 cm) | 0.01903 ± 0.00099 (1.903 ± 0.099 cm) | 0.9609 | 0.7043 |
| walking_rpy | held out | 0.03863 ± 0.00023 (3.863 ± 0.023 cm) | 0.03489 ± 0.00007 (3.489 ± 0.007 cm) | 0.03263 ± 0.00008 (3.263 ± 0.008 cm) | 0.8448 | 0.9353 |
| fr2_desk_with_person | held out | 0.14171 ± 0.00293 (14.171 ± 0.293 cm) | 0.16687 ± 0.00172 (16.687 ± 0.172 cm) | 0.15957 ± 0.00115 (15.957 ± 0.115 cm) | 1.1261 | 0.9563 |
| TUM-9 arithmetic mean | 9 | 0.03455 (3.455 cm) | 0.03527 (3.527 cm) | 0.03272 (3.272 cm) | 0.8309 | 0.9210 |
| TUM-9 geometric mean | 9 | 0.02242 (2.242 cm) | 0.01949 (1.949 cm) | 0.01781 (1.781 cm) | 0.7944 | 0.9138 |

### Sim3 ATE

| Sequence or aggregate | Split / N | FF (m) | SafeP1 (m) | v7 (m) | v7 / FF | v7 / SafeP1 |
| --- | --- | --- | --- | --- | --- | --- |
| sitting_static | in dev | 0.00477 ± 0.00000 (0.477 ± 0.000 cm) | 0.00476 ± 0.00000 (0.476 ± 0.000 cm) | 0.00477 ± 0.00000 (0.477 ± 0.000 cm) | 0.9989 | 1.0009 |
| sitting_xyz | held out | 0.00846 ± 0.00001 (0.846 ± 0.001 cm) | 0.00850 ± 0.00000 (0.850 ± 0.000 cm) | 0.00845 ± 0.00001 (0.845 ± 0.001 cm) | 0.9994 | 0.9947 |
| sitting_rpy | held out | 0.02114 ± 0.00001 (2.114 ± 0.001 cm) | 0.02097 ± 0.00001 (2.097 ± 0.001 cm) | 0.02099 ± 0.00000 (2.099 ± 0.000 cm) | 0.9931 | 1.0010 |
| sitting_halfsphere | held out | 0.01367 ± 0.00004 (1.367 ± 0.004 cm) | 0.01388 ± 0.00002 (1.388 ± 0.002 cm) | 0.01387 ± 0.00003 (1.387 ± 0.003 cm) | 1.0150 | 0.9995 |
| walking_static | held out | 0.00470 ± 0.00002 (0.470 ± 0.002 cm) | 0.00476 ± 0.00002 (0.476 ± 0.002 cm) | 0.00473 ± 0.00001 (0.473 ± 0.001 cm) | 1.0049 | 0.9935 |
| walking_xyz | in dev | 0.01215 ± 0.00002 (1.215 ± 0.002 cm) | 0.01212 ± 0.00005 (1.212 ± 0.005 cm) | 0.01221 ± 0.00003 (1.221 ± 0.003 cm) | 1.0051 | 1.0074 |
| walking_halfsphere | in dev | 0.01567 ± 0.00005 (1.567 ± 0.005 cm) | 0.01550 ± 0.00002 (1.550 ± 0.002 cm) | 0.01555 ± 0.00003 (1.555 ± 0.003 cm) | 0.9927 | 1.0038 |
| walking_rpy | held out | 0.03309 ± 0.00007 (3.309 ± 0.007 cm) | 0.03235 ± 0.00001 (3.235 ± 0.001 cm) | 0.03166 ± 0.00010 (3.166 ± 0.010 cm) | 0.9566 | 0.9786 |
| fr2_desk_with_person | held out | 0.01162 ± 0.00025 (1.162 ± 0.025 cm) | 0.01144 ± 0.00038 (1.144 ± 0.038 cm) | 0.01163 ± 0.00021 (1.163 ± 0.021 cm) | 1.0007 | 1.0167 |
| TUM-9 arithmetic mean | 9 | 0.01392 (1.392 cm) | 0.01381 (1.381 cm) | 0.01376 (1.376 cm) | 0.9963 | 0.9996 |
| TUM-9 geometric mean | 9 | 0.01167 (1.167 cm) | 0.01163 (1.163 cm) | 0.01162 (1.162 cm) | 0.9961 | 0.9995 |

## Table 3 — 29-sequence cross-domain comparison

| Sequence | Split | Units | FF SE3 / Sim3 | SafeP1 SE3 / Sim3 | v7 SE3 / Sim3 | SE3 winner | Sim3 winner | FPS FF / SafeP1 / v7 | Peak MiB FF / SafeP1 / v7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon | in_dev | m | 0.02773 / 0.02647 | 0.02753 / 0.02606 | 0.02738 / 0.02617 | v7 | SafeP1 | 4.68 / 4.76 / 3.87 | 13043 / 13377 / 13461 |
| bonn_balloon2 | held_out | m | 0.02481 / 0.02475 | 0.02546 / 0.02502 | 0.02535 / 0.02501 | FF | FF | 4.73 / 4.76 / 3.82 | 11559 / 11611 / 11563 |
| bonn_crowd | in_dev | m | 0.03159 / 0.01307 | 0.01565 / 0.01312 | 0.01589 / 0.01322 | SafeP1 | FF | 4.92 / 4.80 / 3.78 | 13375 / 13371 / 13343 |
| bonn_crowd2 | held_out | m | 0.02519 / 0.02125 | 0.02121 / 0.02104 | 0.02091 / 0.02085 | v7 | v7 | 4.74 / 4.76 / 3.77 | 11645 / 11613 / 11761 |
| bonn_crowd3 | held_out | m | 0.01742 / 0.01736 | 0.01745 / 0.01745 | 0.01742 / 0.01741 | FF | FF | 5.04 / 5.04 / 3.96 | 12417 / 11609 / 11435 |
| bonn_person_tracking | held_out | m | 0.04192 / 0.03401 | 0.04829 / 0.03683 | 0.04723 / 0.03670 | FF | FF | 5.30 / 5.29 / 4.07 | 11505 / 11505 / 11385 |
| bonn_person_tracking2 | held_out | m | 0.03689 / 0.02940 | 0.03071 / 0.03021 | 0.03071 / 0.03032 | SafeP1 | FF | 5.49 / 5.49 / 4.29 | 10607 / 10607 / 11437 |
| bonn_moving_no_box | held_out | m | 0.01711 / 0.01611 | 0.01608 / 0.01577 | 0.01625 / 0.01577 | SafeP1 | v7 | 5.88 / 5.82 / 4.77 | 10917 / 10917 / 11115 |
| bonn_moving_no_box2 | held_out | m | 0.07515 / 0.02307 | 0.02879 / 0.02431 | 0.02820 / 0.02430 | v7 | FF | 5.89 / 5.89 / 4.67 | 11483 / 11493 / 11587 |
| sitting_static | in_dev | m | 0.01294 / 0.00477 | 0.00488 / 0.00476 | 0.00490 / 0.00477 | SafeP1 | SafeP1 | 5.97 / 6.01 / 5.17 | 12527 / 13073 / 14239 |
| sitting_xyz | held_out | m | 0.00908 / 0.00846 | 0.01062 / 0.00850 | 0.00893 / 0.00845 | v7 | v7 | 6.37 / 6.41 / 5.25 | 11605 / 10863 / 11175 |
| sitting_rpy | held_out | m | 0.02157 / 0.02114 | 0.02143 / 0.02097 | 0.02203 / 0.02099 | SafeP1 | SafeP1 | 4.64 / 4.68 / 3.70 | 11617 / 12267 / 11773 |
| sitting_halfsphere | held_out | m | 0.03974 / 0.01367 | 0.03144 / 0.01388 | 0.02989 / 0.01387 | v7 | FF | 5.43 / 5.44 / 4.31 | 11657 / 11657 / 11827 |
| walking_static | held_out | m | 0.00615 / 0.00470 | 0.00476 / 0.00476 | 0.00510 / 0.00473 | SafeP1 | FF | 6.08 / 5.99 / 5.06 | 10901 / 10673 / 10821 |
| walking_xyz | in_dev | m | 0.02135 / 0.01215 | 0.01557 / 0.01212 | 0.01239 / 0.01221 | v7 | SafeP1 | 5.28 / 5.22 / 4.29 | 12889 / 14317 / 13413 |
| walking_halfsphere | in_dev | m | 0.01980 / 0.01567 | 0.02702 / 0.01550 | 0.01903 / 0.01555 | v7 | SafeP1 | 4.66 / 4.66 / 3.71 | 13355 / 13377 / 13709 |
| walking_rpy | held_out | m | 0.03863 / 0.03309 | 0.03489 / 0.03235 | 0.03263 / 0.03166 | v7 | v7 | 4.39 / 4.37 / 3.37 | 11887 / 11887 / 11793 |
| fr2_desk_with_person | held_out | m | 0.14171 / 0.01162 | 0.16687 / 0.01144 | 0.15957 / 0.01163 | FF | SafeP1 | 25.74 / 26.21 / 22.50 | 5619 / 5627 / 5791 |
| downtown1 | in_dev | m | 0.48430 / 0.14784 | 0.41911 / 0.11142 | 0.38178 / 0.10896 | v7 | v7 | 3.69 / 3.65 / 2.68 | 11751 / 11565 / 11893 |
| downtown2 | in_dev | m | 0.59683 / 0.24006 | 0.71207 / 0.19294 | 0.57960 / 0.18922 | v7 | v7 | 4.00 / 4.00 / 2.93 | 14569 / 14513 / 14581 |
| downtown3 | in_dev | m | 0.31951 / 0.12913 | 0.27377 / 0.13121 | 0.27515 / 0.11840 | SafeP1 | v7 | 3.84 / 3.77 / 2.81 | 11783 / 11673 / 11797 |
| downtown4 | in_dev | m | 0.31939 / 0.30317 | 0.24848 / 0.23770 | 0.28284 / 0.28044 | SafeP1 | SafeP1 | 4.44 / 4.42 / 3.30 | 13943 / 14247 / 14439 |
| downtown5 | in_dev | m | 0.75064 / 0.25955 | 0.64951 / 0.23892 | 0.72159 / 0.24970 | SafeP1 | SafeP1 | 4.40 / 4.40 / 3.17 | 14295 / 14297 / 14503 |
| downtown6 | in_dev | m | 1.19409 / 0.52856 | 0.73444 / 0.37987 | 0.67150 / 0.35867 | v7 | v7 | 3.52 / 3.51 / 2.65 | 15215 / 15193 / 15373 |
| downtown7 | in_dev | m | 0.72324 / 0.16785 | 0.81796 / 0.05322 | 0.60322 / 0.05314 | v7 | v7 | 3.50 / 3.47 / 2.61 | 15301 / 15389 / 15465 |
| train_004_01658-01721 | in_dev | game_units | 1.67981 / 0.59249 | 0.47108 / 0.33381 | 0.45490 / 0.27570 | v7 | v7 | 1.11 / 1.13 / 0.92 | 8787 / 9851 / 9337 |
| train_010_00245-00308 | in_dev | game_units | 34.86216 / 18.83919 | 34.19271 / 22.06790 | 33.45691 / 23.37405 | v7 | FF | 1.33 / 1.25 / 0.97 | 11061 / 10925 / 11119 |
| train_031_00042-00105 | in_dev | game_units | 4.37024 / 1.23714 | 2.07209 / 1.15264 | 1.76915 / 1.42446 | v7 | SafeP1 | 1.39 / 1.34 / 1.10 | 10450 / 10565 / 10497 |
| train_034_00956-01019 | in_dev | game_units | 2.52042 / 0.02443 | 1.77756 / 0.02426 | 1.85243 / 0.02298 | SafeP1 | v7 | 1.92 / 1.87 / 1.57 | 8201 / 9105 / 7993 |

### Geometric means and strict sequence wins

The all-29 row uses per-sequence ratios to FF so that metre and VIPER game-unit trajectories contribute to a unitless comparison. Exact ties appear in the sequence table and receive zero strict wins.

| Group | Units | SE3 GM FF / SafeP1 / v7 | Sim3 GM FF / SafeP1 / v7 | SE3 wins FF / SafeP1 / v7 | Sim3 wins FF / SafeP1 / v7 |
| --- | --- | --- | --- | --- | --- |
| Bonn-9 | m | 0.02988 / 0.02414 / 0.02403 | 0.02193 / 0.02226 / 0.02226 | 3 / 3 / 3 | 6 / 1 / 2 |
| Bonn-8 | m | 0.03196 / 0.02514 / 0.02501 | 0.02258 / 0.02294 / 0.02295 | 2 / 3 / 3 | 5 / 1 / 2 |
| TUM-9 | m | 0.02242 / 0.01949 / 0.01781 | 0.01167 / 0.01163 / 0.01162 | 1 / 3 / 5 | 2 / 5 / 2 |
| DROID-W Outdoor-7 | m | 0.56820 / 0.50099 / 0.46957 | 0.22796 / 0.16435 / 0.16449 | 0 / 3 / 4 | 0 / 2 / 5 |
| VIPER-4 | game_units | 5.03962 / 2.77533 / 2.65752 | 0.76215 / 0.67367 / 0.67772 | 0 / 1 / 3 | 1 / 1 / 2 |
| Held-out-13 | m | 0.02771 / 0.02471 / 0.02417 | 0.01755 / 0.01773 / 0.01769 | 4 / 4 / 5 | 7 / 2 / 4 |
| Real-25 | m | 0.06147 / 0.05225 / 0.04959 | 0.03366 / 0.03084 / 0.03084 | 4 / 9 / 12 | 8 / 8 / 9 |
| All-29 | dimensionless ratio to FF | 1.00000 / 0.80070 / 0.76085 | 1.00000 / 0.91164 / 0.91246 | 4 / 10 / 15 | 9 / 9 / 11 |

## Table 4 — Held-out v7 regime and gauge

Numerical values are three-seed means over recorded entries. Skip counts list the number of seeds within the deadzone.

| Sequence | ρ | z90 (m) | w conflict | w short | w long | Pass 1 γ | Gauge log deadzone | s t25 | s cs | Applied scale | Gate ms/BA | Skipped |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bonn_balloon2 | 0.032068 | 3.3813 | 0 | 1 | 0 | 0.001 | 0 | 0.99393 | 0.99222 | 0.99393 | 0.42343 | 0/3 |
| bonn_crowd2 | 0.037202 | 3.3763 | 0 | 1 | 0 | 0.001 | 0 | 0.87444 | 0.86606 | 0.87444 | 0.405 | 0/3 |
| bonn_crowd3 | 0.036956 | 3.4654 | 0 | 1 | 0 | 0.001 | 0 | 0.96606 | 0.96963 | 0.96606 | 0.40436 | 0/3 |
| bonn_person_tracking | 0.033 | 2.8551 | 0 | 1 | 0 | 0.001 | 0 | 0.96997 | 0.96724 | 0.96997 | 0.39196 | 0/3 |
| bonn_person_tracking2 | 0.030742 | 3.2165 | 0 | 1 | 0 | 0.001 | 0 | 0.97461 | 0.97373 | 0.97461 | 0.40052 | 0/3 |
| bonn_moving_no_box | 0.023202 | 2.8771 | 0 | 1 | 0 | 0.001 | 0 | 1.0081 | 1.0062 | 1.0081 | 0.36571 | 0/3 |
| bonn_moving_no_box2 | 0.028743 | 2.972 | 0 | 1 | 0 | 0.001 | 0 | 0.92077 | 0.92246 | 0.92077 | 0.37453 | 0/3 |
| sitting_xyz | 0.074335 | 9.4662 | 1 | 0 | 0 | 0.001184 | 0.025 | 1.0173 | 1.0165 | 1 | 0.36791 | 3/3 |
| sitting_rpy | 0.10214 | 7.6698 | 1 | 0 | 0 | 0.0011969 | 0.025 | 0.92583 | 0.91797 | 0.92583 | 0.40291 | 0/3 |
| sitting_halfsphere | 0.046934 | 6.5076 | 0.04589 | 0.95411 | 0 | 0.0010041 | 0.0011473 | 1.0205 | 1.0157 | 1.0205 | 0.40407 | 0/3 |
| walking_static | 0.10548 | 9.9242 | 1 | 0 | 0 | 0.0011926 | 0.025 | 0.9941 | 0.94977 | 0.99858 | 0.36473 | 1/3 |
| walking_rpy | 0.098868 | 7.6809 | 1 | 0 | 0 | 0.0011822 | 0.025 | 1.0453 | 1.033 | 1.0453 | 0.40191 | 0/3 |
| fr2_desk_with_person | 0.038268 | 4.1334 | 0 | 1 | 0 | 0.001 | 0 | 0.98698 | 0.98234 | 0.98698 | 0.40172 | 0/3 |

## Held-out Stage 2C ratio diagnostics

The parent gate uses SE3 limits 1.00 for the mean and 1.05 for each seed. Sim3 limits are 1.05 and 1.10. The original absolute caps belong to historical canaries. The checklist records all three pairwise comparisons, each seed, each support and the three ratio cutoffs.

### OWN_OUTPUT_SUPPORT

| Sequence | v7 / FF SE3 | SE3 mean gate | v7 / FF Sim3 | Sim3 mean gate |
| --- | --- | --- | --- | --- |
| bonn_balloon2 | 1.0217 | False | 1.0104 | True |
| bonn_crowd2 | 0.8302 | True | 0.9811 | True |
| bonn_crowd3 | 1.0001 | False | 1.0031 | True |
| bonn_person_tracking | 1.1267 | False | 1.0790 | False |
| bonn_person_tracking2 | 0.8325 | True | 1.0315 | True |
| bonn_moving_no_box | 0.9498 | True | 0.9788 | True |
| bonn_moving_no_box2 | 0.3752 | True | 1.0536 | False |
| sitting_xyz | 0.9839 | True | 0.9994 | True |
| sitting_rpy | 1.0213 | False | 0.9931 | True |
| sitting_halfsphere | 0.7521 | True | 1.0150 | True |
| walking_static | 0.8296 | True | 1.0049 | True |
| walking_rpy | 0.8448 | True | 0.9566 | True |
| fr2_desk_with_person | 1.1261 | False | 1.0007 | True |

### PAIRWISE_INTERSECTION

| Sequence | v7 / FF SE3 | SE3 mean gate | v7 / FF Sim3 | Sim3 mean gate |
| --- | --- | --- | --- | --- |
| bonn_balloon2 | 1.0217 | False | 1.0104 | True |
| bonn_crowd2 | 0.8302 | True | 0.9811 | True |
| bonn_crowd3 | 1.0001 | False | 1.0031 | True |
| bonn_person_tracking | 1.1267 | False | 1.0790 | False |
| bonn_person_tracking2 | 0.8325 | True | 1.0315 | True |
| bonn_moving_no_box | 0.9498 | True | 0.9788 | True |
| bonn_moving_no_box2 | 0.3752 | True | 1.0536 | False |
| sitting_xyz | 0.9839 | True | 0.9994 | True |
| sitting_rpy | 1.0213 | False | 0.9931 | True |
| sitting_halfsphere | 0.7521 | True | 1.0150 | True |
| walking_static | 0.8296 | True | 1.0049 | True |
| walking_rpy | 0.8448 | True | 0.9566 | True |
| fr2_desk_with_person | 1.1261 | False | 1.0007 | True |

### INTERSECTION_OF_ALL_THREE_METHODS

| Sequence | v7 / FF SE3 | SE3 mean gate | v7 / FF Sim3 | Sim3 mean gate |
| --- | --- | --- | --- | --- |
| bonn_balloon2 | 1.0217 | False | 1.0104 | True |
| bonn_crowd2 | 0.8302 | True | 0.9811 | True |
| bonn_crowd3 | 1.0001 | False | 1.0031 | True |
| bonn_person_tracking | 1.1267 | False | 1.0790 | False |
| bonn_person_tracking2 | 0.8325 | True | 1.0315 | True |
| bonn_moving_no_box | 0.9498 | True | 0.9788 | True |
| bonn_moving_no_box2 | 0.3752 | True | 1.0536 | False |
| sitting_xyz | 0.9839 | True | 0.9994 | True |
| sitting_rpy | 1.0213 | False | 0.9931 | True |
| sitting_halfsphere | 0.7521 | True | 1.0150 | True |
| walking_static | 0.8296 | True | 1.0049 | True |
| walking_rpy | 0.8448 | True | 0.9566 | True |
| fr2_desk_with_person | 1.1261 | False | 1.0007 | True |

## Seals and delivery

Results from the historical 16-sequence matrix are linked to commit \`2b56a24893f8d4c0231c83a73713ddf15ed2ee81\`. PRE_GT_SEAL.json records all three lineages. Separate wave files record the complete prediction seals.

The owned GPU scratch was cleaned after both waves passed local integrity checks and scoring. The RTX 3090 remained online and reported 0 MiB in POWER_POLICY_FINAL_CHECK.json.
