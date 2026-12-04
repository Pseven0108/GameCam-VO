# Phase 1d Physics Probe

The four specified seed-43 runs completed in 42.4 GPU minutes. One separate GPU contract probe passed at the 0.015 cap. This phase ends with the physics measurements.

## Final full trajectory

ATE RMSE is measured in meters on candidate/parent common poses. Disposition checks both required support sets.

| Probe | Sequence | Candidate SE3 | Parent SE3 | SE3 limit | Candidate Sim3 | Parent Sim3 | Sim3 limit | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1 | downtown7 | 0.599364 | 0.725313 | 0.650000 | 0.053197 | 0.166663 | 0.168000 | PASS |
| P2 | downtown5 | 0.718803 | 0.751241 | 0.720000 | 0.248002 | 0.259539 | — | PASS |
| P3 | downtown3 | 0.275987 | 0.315046 | 0.315000 | 0.119889 | 0.130085 | 0.136600 | PASS |
| P4 | downtown6 | 0.665393 | 1.199993 | 1.200000 | 0.363247 | 0.531572 | 0.550000 | PASS |

## Online keyframes

The online rows use the pairwise common poses at causal release. These measurements are separate from the final trajectory gates.

| Probe | Common poses | Candidate SE3 | Parent SE3 | Candidate Sim3 | Parent Sim3 |
| --- | --- | --- | --- | --- | --- |
| P1 | 244 | 1.617641 | 1.933928 | 1.449619 | 1.720336 |
| P2 | 185 | 0.733615 | 0.776607 | 0.267465 | 0.269143 |
| P3 | 188 | 0.329496 | 0.311871 | 0.164247 | 0.164513 |
| P4 | 262 | 1.914589 | 1.807247 | 1.726729 | 1.612043 |

## Observed BA parameters

| Probe | Cap | Online mean kernel gamma | Online mean strength | Mean online gamma × strength | Final Pass 1 kernel gamma | Final Pass 1 gamma × strength |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | 0.010000 | 0.010000 | 0.409918 | 0.004099 | 0.010000 | 0.004442 |
| P2 | 0.015000 | 0.014853 | 0.841589 | 0.012500 | 0.014100 | 0.012500 |
| P3 | 0.015000 | 0.014582 | 0.857227 | 0.012500 | 0.014049 | 0.012500 |
| P4 | 0.015000 | 0.014555 | 0.858826 | 0.012500 | 0.014147 | 0.012500 |

The online averages weight each logged BA call equally. The product uses each call’s mean strength over eligible pixels.

The B2b online algorithm and Final BA adapter match the frozen files byte for byte. The Cap15 algorithm changes only the three requested protocol constants with the same Final BA adapter. Both batches passed local and remote CPU checks and the frozen runtime audits.

Both output sets were hashed before scoring began. The historical Stage 2C reference metrics reproduced with zero numeric difference. PROBE_COMPARISON.csv includes the online and final stages on both pose supports. An empty online result indicates insufficient matched poses on that support.

P1 measures Downtown7 at one seed. The results cover the four registered sequence and method pairs.
