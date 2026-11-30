# CPU validation

The scoring and replay checks were executed with the existing `gamecam-vo` Python environment.

Command: `D:\aaa\envs\gamecam-vo\python.exe -m pytest -q analysis_cpu\test_replay_scale_outputs.py analysis_cpu\test_score_scale_outputs.py`

Result: **18 passed**. This validates the CPU replay/scoring contracts and does not constitute a second GPU run.

Key regression checks cover native keyframe counts from COMPLETE receipts, rejection of unknown arms, Sim3 invariance under uniform trajectory scaling, and adjacent-keyframe RPE using neighboring retained keyframes even when their RGB frame gaps exceed one.
