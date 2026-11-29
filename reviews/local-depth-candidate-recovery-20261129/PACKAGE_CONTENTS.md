# Review entry point

Start at FINAL_REVIEW.md and FAILURE_CAUSE_FINAL.md. This package includes12 completed64-frame trajectories, all3 preserved failed attempts, all auxiliary NPZ proposals, native frontend/keyframe states, scalar events, source, configurations, seeds, root-cause C++ traces, allocator snapshots, dmesg, CPU tests and independently recalculated metrics.

candidate/reports and candidate/evaluation contain the unmodified historical stopped-stage records. Those records describe the historical4-success/1-failure state only. The authoritative resumed status is reports/FINAL_SCHEDULE_COMPLETE.json and evaluation/full/RESULTS.json. An unexecuted earlier evaluator adaptation is retained for audit history; final scoring used recovery_scripts/evaluate_final.py.

Raw RGB/GT, cached network predictions, weights, compiled extensions, environment binaries and credentials are excluded. Memory snapshots are allocator metadata, not model state or tensor values. Input identities are preserved in the freeze manifests. GPU cache-residency controls are disclosed as execution deviations.
