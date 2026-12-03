# Stage 2C Standard Robustness review

Read FINAL_REVIEW.md first. The candidate failed the preregistered robustness gates: real SE3 mean 9/12 and single pairs 27/36 meet the thresholds. This packet covers 96 completed runs (80 new plus 16 explicitly reused), 48 matched pairs, three seeds, three trajectory stages and two supports.

The package includes every metric/RPE table, paired and three-seed summaries, all gate decisions, prediction-only TUM trajectories, telemetry, code and hash audits. Dense NPZ, raw RGB, raw GT coordinates, weights and environment binaries remain outside the review. The original 2,605-file pre-GT seal and complete local evidence are retained.

Algorithms and evaluator functions are unchanged from the frozen parent/v4 core. Public control.py redacts connection settings only; see CODE_REDACTIONS.json. GT logs for new Downtown sequences are restricted to frozen RGB time support before the same strict 0.1s one-to-one association; see GT_TIME_SUPPORT_ADMISSION.json.

Historical v4 review commit: `4e88752685a145a428589bfccba41a2f36319b4e`. The current experiment has not started any subsequent stage.
