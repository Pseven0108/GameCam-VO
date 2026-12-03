# Stage B1a · Online Metric3D prior weighting

**All 39 new runs completed. No candidate cleared the preregistered gates.** A5 + Range lowered final SE3 ATE on all three target Downtown sequences. For walking_halfsphere, it increased online SE3 ATE by 19.4% and moved the alignment scale farther from 1. The three protected VIPER windows failed the 5% SE3 margin for all new arms. B1b and B2 remain unstarted.

The comparison uses one seed (43), 13 frozen M3D_FocalFix references, and three new arms. Uniform uses prior strength 0.36. A5 uses TASK011B ValidityAwareMax on Metric3D confidence and horizontal flip disagreement. A5 + Range multiplies A5 by a distance factor using z₀ = 3 m and a 0.05 floor on the factor. The floor and numerical interpretations of material scale improvement and canary regression were chosen and sealed before GPU runs. Online weighting covers both initialization stages and the frontend main loop. Native U/W, prior-free Final BA (7 + 12), and Filler are inherited.

## Final full trajectory SE3 ATE

All four methods share scored timestamps. Units are meters for real-world sequences and game units for VIPER.

| Sequence | Parent | Uniform | A5 | A5 + Range |
| --- | --- | --- | --- | --- |
| downtown1 | 0.48480 | 0.45932 | 0.46047 | 0.41546 |
| downtown3 | 0.31505 | 0.27063 | 0.29528 | 0.26387 |
| bonn_crowd | 0.03055 | 0.02959 | 0.02875 | 0.02672 |
| walking_xyz | 0.02209 | 0.02126 | 0.01737 | 0.01553 |
| walking_halfsphere | 0.01979 | 0.02189 | 0.01976 | 0.02075 |
| downtown2 | 0.59518 | 0.55928 | 0.55834 | 0.44887 |
| downtown6 | 1.19999 | 0.99262 | 0.99955 | 0.84060 |
| downtown7 | 0.72531 | 0.74560 | 0.63309 | 0.59076 |
| sitting_static | 0.01295 | 0.01375 | 0.01395 | 0.00815 |
| Day004 | 1.67965 | 3.39651 | 2.95176 | 6.02272 |
| Night010 | 34.86137 | 35.05021 | 34.14110 | 31.50825 |
| Rain031 | 4.36938 | 6.68761 | 5.58203 | 10.72672 |
| Snow034 | 2.90317 | 3.60081 | 3.55305 | 5.48564 |

## Target alignment scale

An alignment scale of 1 means no global rescaling is needed. The target gate requires a reduction of at least 10% in absolute log-scale error and a lower SE3 ATE on every target at both stages.

| Sequence | Stage | Parent | Uniform | A5 | A5 + Range |
| --- | --- | --- | --- | --- | --- |
| downtown6 | online_keyframes | 1.1107 | 1.1068 | 1.1097 | 1.0995 |
| downtown6 | final_full | 1.1474 | 1.1177 | 1.1180 | 1.0969 |
| downtown7 | online_keyframes | 1.1225 | 1.1064 | 1.0975 | 1.0784 |
| downtown7 | final_full | 1.0950 | 1.1005 | 1.0840 | 1.0779 |
| downtown2 | online_keyframes | 1.0280 | 1.0263 | 1.0265 | 1.0213 |
| downtown2 | final_full | 1.0269 | 1.0248 | 1.0250 | 1.0194 |
| walking_halfsphere | online_keyframes | 1.0361 | 1.0501 | 1.0502 | 1.0578 |
| walking_halfsphere | final_full | 1.0255 | 1.0324 | 1.0251 | 1.0288 |

## Comparison with Uniform 0.36

Final SE3 ATE change on common support. Negative values indicate lower error. A5 brings mixed changes against Uniform. Range gives a stronger improvement on the target Downtown sequences and larger SE3 losses on Day, Rain, and Snow. Actual average weights differ across the arms, so this design does not isolate the effect of spatial selection at equal weight.

| Sequence | A5 vs Uniform | A5 + Range vs Uniform |
| --- | --- | --- |
| downtown1 | +0.3% | -9.5% |
| downtown3 | +9.1% | -2.5% |
| bonn_crowd | -2.9% | -9.7% |
| walking_xyz | -18.3% | -26.9% |
| walking_halfsphere | -9.8% | -5.2% |
| downtown2 | -0.2% | -19.7% |
| downtown6 | +0.7% | -15.3% |
| downtown7 | -15.1% | -20.8% |
| sitting_static | +1.5% | -40.7% |
| Day004 | -13.1% | +77.3% |
| Night010 | -2.6% | -10.1% |
| Rain031 | -16.5% | +60.4% |
| Snow034 | -1.3% | +52.3% |

| Method | Mean valid strength | Sequence range | Median Downtown wall seconds | Peak MiB |
| --- | --- | --- | --- | --- |
| Uniform | 0.360 | 0.360–0.360 | 526.8 | 15425 |
| A5 | 0.363 | 0.308–0.392 | 711.5 | 15305 |
| A5 + Range | 0.161 | 0.073–0.214 | 713.7 | 15489 |

The strength summary averages the online BA receipts over the valid prior pixels of current keyframe slots. Each BA call has equal weight within its sequence. The wall clock includes the full run from process launch through output saving. These runs test causal processing. They do not establish real-time throughput.

## Preregistered gates

| Arm | Support | Total | Target SE3 | Target scale | Canary SE3 | Canary Sim3 | Static scale | VIPER Day/Rain/Snow |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Uniform | Own | 24/41 | 5/8 | 2/8 | 8/10 | 7/10 | 2/2 | 0/3 |
| A5 | Own | 26/41 | 7/8 | 3/8 | 8/10 | 6/10 | 2/2 | 0/3 |
| A5 + Range | Own | 26/41 | 6/8 | 5/8 | 9/10 | 4/10 | 2/2 | 0/3 |
| Uniform | Common | 24/41 | 5/8 | 2/8 | 8/10 | 7/10 | 2/2 | 0/3 |
| A5 | Common | 26/41 | 7/8 | 3/8 | 8/10 | 6/10 | 2/2 | 0/3 |
| A5 + Range | Common | 26/41 | 6/8 | 5/8 | 9/10 | 4/10 | 2/2 | 0/3 |

Canary gates apply to downtown1, downtown3, bonn_crowd, walking_xyz and sitting_static at online_keyframes and final_full. The upper relative margin is 5% for SE3 and Sim3. sitting_static also requires its scale ratio to stay in [0.5, 2]. The CSV contains every gate decision and threshold. Night010 is reported separately.

## Night010

| Arm | SE3 ATE | Sim3 ATE | Alignment scale | Raw path ratio |
| --- | --- | --- | --- | --- |
| Parent | 34.8614 | 20.9205 | 57.0456 | 0.0398 |
| Uniform | 35.0502 | 32.4914 | 24.8506 | 0.1037 |
| A5 | 34.1411 | 29.1833 | 9.5537 | 0.4049 |
| A5 + Range | 31.5083 | 7.4874 | 8.9478 | 0.1371 |

Range reduced both Night errors and improved global scale. The remaining alignment scale is about 8.95 and the raw path remains much shorter than the reference. Rain shows an opposite effect across metrics: Range improves shape after rescaling to 0.09158 Sim3 ATE, while SE3 rises to 10.7267 and the required scale reaches about 6.01.

## Verification

Local and remote CPU tests passed 10/10 each. The isolated GPU check used actual first-local-BA input. Its worst absolute difference was 4.77e-07, with rtol 1e-4 and atol 1e-5. The first Metric3D probe returned zero depth and low-resolution disparity difference and restored CPU/CUDA/Python/NumPy RNG states. All 39 new outputs passed dispatch and configuration audits, and all 52 trajectories cover every frozen input frame. The complete GPU runs totaled 3.24 hours and peaked at 15,489 MiB.

The 1,529-file pre-GT seal was reverified before scoring. The 39 parent sequence/stage rows reproduced the historical metrics with zero difference. The expanded packet includes 312 rows on own and four-method common support, all three stages, aligned and raw RPE, trajectory coverage, weight and resource telemetry, and the independent CPU scoring code. Downtown2/6/7 retain the frozen RGB time interval and the historical 0.1 s one-to-one GT match.

The RTX 3090 instance was kept online. The power receipt records GPU idle and cleanup status.
