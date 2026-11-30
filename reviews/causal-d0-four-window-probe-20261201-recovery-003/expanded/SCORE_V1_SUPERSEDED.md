The first scoring pass in the parent `analysis_cpu` folder is retained for audit but is superseded.

Before final scoring, review found two defects: the keyframe count column used the 64-frame export length, and online `raw_rpe1` counted only pairs exactly one RGB frame apart rather than adjacent retained keyframes. The corrected scorer writes to `score_v2`, reports actual keyframe counts from run receipts, and adds adjacent-common-KF RPE. The final report uses only `score_v2`.
