# Local cross-view prior consistency pilot

Approved scope: four sequential local RTX5060 runs, one existing Train Day004 window, seed43. Remote experiment is never connected to or changed.

Arms: BASE, A5, CONSISTENCY_A5, UNIFORM_A5. Per-source uniform attenuation preserves A5 spatial variation and matches the counterfactual cross-view arm's prior mass on the exact same current state. It does not guarantee equal mass across different evolving trajectories.

The two-view gate is a heuristic inspired by MP-SfM occlusion-aware depth consistency, not a reproduction of its calibrated covariance test. Gate is computed at BA entry and held for native inner iterations. Missing, occluded, or geometry-ambiguous evidence retains the prior. At least two earlier neighbors must disagree; strength floor0.5. The existing A5 CUDA extension is reused read-only. No new model or CUDA compilation.

All local numerical/backend/buffer differences remain explicitly separate from remote formal experiments. Draft protocol/code are preserved in candidate/reports/PRE_APPROVAL_CPU_PROTOTYPE.
