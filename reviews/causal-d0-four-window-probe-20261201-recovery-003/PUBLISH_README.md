# VIPER four-window D=0 causal-scale probe — recovery 003

Status: **complete; exploratory evidence only**.

Recovery 003 completed four 64-frame local RTX 5060 runs at seed 43 and scored the sealed outputs using the CPU evaluator. No remote server connection, new depth inference, or additional GPU retry was used during scoring.

- [Final report](expanded/FINAL_REVIEW.md)
- [Methodology and limitations](expanded/METHODOLOGY_AND_LIMITATIONS.md)
- [Full review ZIP](GAMECAM_CAUSAL_D0_FOUR_WINDOW_PROBE_REVIEW.zip)
- [ZIP SHA-256](GAMECAM_CAUSAL_D0_FOUR_WINDOW_PROBE_REVIEW.zip.sha256)
- Expanded evidence files are in [expanded/](expanded/).

The ZIP contains 207 members. ZIP CRC passed, all 206 entries in the internal SHA-256 manifest matched, and the expanded contents matched the archive byte-for-byte. ZIP SHA-256: `94117b38c302353999fd7f314fb42645817592c0ae9d196686517fe4659d2c23`.

D=0 disabled Metric3D regularization only during initialized frontend main-loop local BA. Initialization remained native; Final BA and Trajectory Filler ran normally. The causal scale candidates were post-run trajectory replays: **zero scale-target BA calls** were made.

The windows were Day `train_004_01658-01721`, Night `train_010_00245-00308`, Rain `train_031_00042-00105`, and Snow `train_034_00956-01019`. All four runs completed. CPU scoring/replay tests passed 18/18.

Results are preliminary: one 64-frame window per environment and one seed do not establish repeatability or cross-scene generalization. Translation is in VIPER game-coordinate units, not metres. The scale-layer candidates did not change BA, pose updates, or keyframe selection.
