# Stage B1b · Adaptive depth prior and SafeP1 confluence

**No arm passed all 41 pilot checks.** The matrix contains 39 new seed-43 runs and 13 frozen parents. The review also includes 13 B1a Range and 13 Stage 2C SafeP1 outputs.

The three new arms use the native Metric3D depth with A5 and a per-frame distance factor. Norm98 divides by the 98th percentile on full-resolution valid pixels before native grid sampling. Its divisor falls back to one below 64 valid pixels. GammaBudget and Confluence apply the same unnormalized weights and multiply online gamma_depth by a factor capped at four. Their mean effective strength depends on how often the cap is reached. Both initialization stages use native BA. Confluence uses the frozen SafeP1 final backend with seven anchored and twelve free native calls.

## Final full SE3 ATE · five-method common support

Real-world units are meters. VIPER uses game units.

| Sequence | Parent | B1a Range | Norm98 | GammaBudget | Confluence |
| --- | --- | --- | --- | --- | --- |
| downtown1 | 0.48480 | 0.41546 | 0.42997 | 0.44165 | 0.40433 |
| downtown3 | 0.31505 | 0.26387 | 0.27916 | 0.33071 | 0.29811 |
| bonn_crowd | 0.03055 | 0.02672 | 0.03053 | 0.02870 | 0.01608 |
| walking_xyz | 0.02209 | 0.01553 | 0.01605 | 0.01478 | 0.01485 |
| walking_halfsphere | 0.01979 | 0.02075 | 0.02068 | 0.01925 | 0.02642 |
| downtown2 | 0.59518 | 0.44887 | 0.49775 | 0.52975 | 0.68745 |
| downtown6 | 1.19999 | 0.84060 | 1.00175 | 1.07099 | 0.73035 |
| downtown7 | 0.72531 | 0.59076 | 0.59799 | 0.56837 | 1.09581 |
| sitting_static | 0.01295 | 0.00815 | 0.01305 | 0.01157 | 0.00489 |
| Day004 | 1.67965 | 6.02272 | 2.72020 | 1.87306 | 0.61147 |
| Night010 | 34.86137 | 31.50825 | 35.17341 | 34.97779 | 33.68542 |
| Rain031 | 4.36938 | 10.72672 | 3.71984 | 6.85694 | 4.14937 |
| Snow034 | 2.90317 | 5.48564 | 2.97879 | 2.98497 | 2.14665 |

## Target scale and error

Each cell lists alignment scale and SE3 ATE on the same five-method support. Alignment scale 1 means no rescaling is needed.

| Sequence | Stage | Parent | B1a Range | Norm98 | GammaBudget | Confluence |
| --- | --- | --- | --- | --- | --- | --- |
| downtown6 | online_keyframes | 1.11200 / 1.80268 | 1.10024 / 1.24759 | 1.10493 / 1.49727 | 1.09964 / 1.70426 | 1.09960 / 1.70425 |
| downtown6 | final_full | 1.14738 / 1.19999 | 1.09691 / 0.84060 | 1.11682 / 1.00175 | 1.12653 / 1.07099 | 1.07911 / 0.73035 |
| downtown7 | online_keyframes | 1.12250 / 1.93393 | 1.07843 / 1.38431 | 1.08850 / 1.57779 | 1.02719 / 2.68629 | 1.02701 / 2.68852 |
| downtown7 | final_full | 1.09495 / 0.72531 | 1.07789 / 0.59076 | 1.07890 / 0.59799 | 1.05414 / 0.56837 | 1.14953 / 1.09581 |
| downtown2 | online_keyframes | 1.02811 / 0.66547 | 1.02131 / 0.53837 | 1.02315 / 0.59415 | 1.02524 / 0.62151 | 1.02525 / 0.62105 |
| downtown2 | final_full | 1.02694 / 0.59518 | 1.01939 / 0.44887 | 1.02148 / 0.49775 | 1.02360 / 0.52975 | 1.03246 / 0.68745 |
| walking_halfsphere | online_keyframes | 1.03613 / 0.02905 | 1.05775 / 0.03467 | 1.05411 / 0.03385 | 1.04773 / 0.03142 | 1.04778 / 0.03144 |
| walking_halfsphere | final_full | 1.02550 / 0.01979 | 1.02880 / 0.02075 | 1.02848 / 0.02068 | 1.02338 / 0.01925 | 1.04616 / 0.02642 |

## Downtown canary shape

| Sequence | Stage | Parent | B1a Range | Norm98 | GammaBudget | Confluence |
| --- | --- | --- | --- | --- | --- | --- |
| downtown1 | online_keyframes | 0.32733 | 0.34708 | 0.34738 | 0.34749 | 0.34730 |
| downtown1 | final_full | 0.14670 | 0.16051 | 0.15926 | 0.15516 | 0.12354 |
| downtown3 | online_keyframes | 0.16492 | 0.18149 | 0.16723 | 0.15884 | 0.15894 |
| downtown3 | final_full | 0.13009 | 0.14637 | 0.14197 | 0.15267 | 0.13233 |

## VIPER scale and shape

| Window | Metric | Parent | B1a Range | Norm98 | GammaBudget | Confluence |
| --- | --- | --- | --- | --- | --- | --- |
| Day004 | sim3_ate_rmse | 0.59222 | 0.86131 | 0.79418 | 0.61285 | 0.35484 |
| Day004 | alignment_scale | 1.06955 | 1.32748 | 1.12065 | 1.07901 | 1.02103 |
| Day004 | raw_path_ratio | 0.92368 | 0.74358 | 0.88158 | 0.91571 | 0.97320 |
| Night010 | sim3_ate_rmse | 20.92054 | 7.48744 | 33.53340 | 26.33879 | 23.10866 |
| Night010 | alignment_scale | 57.04565 | 8.94782 | 38.16875 | 54.81985 | 12.54119 |
| Night010 | raw_path_ratio | 0.03978 | 0.13712 | 0.06349 | 0.10984 | 0.22129 |
| Rain031 | sim3_ate_rmse | 1.22536 | 0.09158 | 1.60192 | 0.92965 | 1.03881 |
| Rain031 | alignment_scale | 1.48672 | 6.00573 | 1.35669 | 2.12436 | 1.45597 |
| Rain031 | raw_path_ratio | 0.66307 | 0.16738 | 0.71756 | 0.46415 | 0.67736 |
| Snow034 | sim3_ate_rmse | 0.02302 | 0.02579 | 0.02433 | 0.02455 | 0.02182 |
| Snow034 | alignment_scale | 1.41695 | 2.25235 | 1.43250 | 1.43379 | 1.27808 |
| Snow034 | raw_path_ratio | 0.70524 | 0.44383 | 0.69771 | 0.69706 | 0.78198 |

## GammaBudget and SafeP1 combination

The four rows of the factorial comparison are Parent, GammaBudget, Stage 2C SafeP1, and Confluence. The interaction in the CSV is Confluence minus GammaBudget minus SafeP1 plus Parent on exactly the same timestamps. Online keyframe differences between GammaBudget and Confluence reflect run variation because their online algorithms are identical and Final BA occurs later.

| Sequence | Parent | GammaBudget | SafeP1 | Confluence | SE3 interaction |
| --- | --- | --- | --- | --- | --- |
| downtown1 | 0.48480 | 0.44165 | 0.41971 | 0.40433 | 0.02777 |
| downtown3 | 0.31505 | 0.33071 | 0.27619 | 0.29811 | 0.00626 |
| bonn_crowd | 0.03055 | 0.02870 | 0.01536 | 0.01608 | 0.00258 |
| walking_xyz | 0.02209 | 0.01478 | 0.01561 | 0.01485 | 0.00655 |
| walking_halfsphere | 0.01979 | 0.01925 | 0.02715 | 0.02642 | -0.00019 |
| downtown2 | 0.59518 | 0.52975 | 0.71521 | 0.68745 | 0.03767 |
| downtown6 | 1.19999 | 1.07099 | 0.73634 | 0.73035 | 0.12301 |
| downtown7 | 0.72531 | 0.56837 | 0.81508 | 1.09581 | 0.43767 |
| sitting_static | 0.01295 | 0.01157 | 0.00488 | 0.00489 | 0.00140 |
| Day004 | 1.67965 | 1.87306 | 0.50017 | 0.61147 | -0.08210 |
| Night010 | 34.86137 | 34.97779 | 34.60598 | 33.68542 | -1.03698 |
| Rain031 | 4.36938 | 6.85694 | 2.40958 | 4.14937 | -0.74778 |
| Snow034 | 2.90317 | 2.98497 | 2.11949 | 2.14665 | -0.05463 |

## Original B1a gates

| Arm | Support | Total | Target SE3 | Target scale | Canary SE3 | Canary Sim3 | Static scale | VIPER Day/Rain/Snow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Norm98 | OWN_OUTPUT_SUPPORT | 31/41 | 6/8 | 5/8 | 10/10 | 6/10 | 2/2 | 2/3 |
| GammaBudget | OWN_OUTPUT_SUPPORT | 27/41 | 6/8 | 4/8 | 9/10 | 5/10 | 2/2 | 1/3 |
| Confluence | OWN_OUTPUT_SUPPORT | 27/41 | 3/8 | 2/8 | 10/10 | 7/10 | 2/2 | 3/3 |
| Norm98 | FOUR_METHODS | 31/41 | 6/8 | 5/8 | 10/10 | 6/10 | 2/2 | 2/3 |
| GammaBudget | FOUR_METHODS | 29/41 | 6/8 | 6/8 | 9/10 | 5/10 | 2/2 | 1/3 |
| Confluence | FOUR_METHODS | 29/41 | 3/8 | 4/8 | 10/10 | 7/10 | 2/2 | 3/3 |
| Norm98 | FIVE_METHODS | 31/41 | 6/8 | 5/8 | 10/10 | 6/10 | 2/2 | 2/3 |
| GammaBudget | FIVE_METHODS | 29/41 | 6/8 | 6/8 | 9/10 | 5/10 | 2/2 | 1/3 |
| Confluence | FIVE_METHODS | 29/41 | 3/8 | 4/8 | 10/10 | 7/10 | 2/2 | 3/3 |

| Method | Real final SE3 <= Parent | Real final Sim3 <= 1.05x |
| --- | --- | --- |
| Norm98 | 7/9 | 7/9 |
| GammaBudget | 8/9 | 6/9 |
| Confluence | 6/9 | 8/9 |
| Stage 2C SafeP1 | 6/9 | 9/9 |

The full Stage 2C real-world gate needs 12 sequences. The present pilot covers nine and excludes bonn_balloon, downtown4, and downtown5. B2 remained unstarted.

## Runtime and effective strength

| Method | Domain | Median z0 | Mean strength | Mean k × strength | Calls at cap | Median wall seconds | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Norm98 | real | 3.102 | 0.364 | 0.364 | 0.0% | 498.1 | 15323 |
| Norm98 | VIPER | 5.833 | 0.271 | 0.271 | 0.0% | 54.6 | 10849 |
| GammaBudget | real | 3.102 | 0.212 | 0.789 | 18.7% | 497.0 | 15293 |
| GammaBudget | VIPER | 5.833 | 0.135 | 0.538 | 100.0% | 53.5 | 10925 |
| Confluence | real | 3.102 | 0.212 | 0.789 | 18.7% | 496.8 | 15439 |
| Confluence | VIPER | 5.833 | 0.135 | 0.538 | 100.0% | 53.5 | 10281 |

The budget statistic summarizes all valid occupied prior slots in each call. The capped compensation and the underlying disparity regularizer determine the actual update. The results establish only the behavior at seed 43.

## Verification

The complete matrix and historical references passed post-delivery SHA256 verification before any GT scoring. The evaluator retains the B1a metrics, including raw and aligned RPE. The local and remote CPU checks and the isolated GPU probe are included. The remote RTX 3090 was left online and idle.
