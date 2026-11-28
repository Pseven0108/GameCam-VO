# VDA streaming Tracker failure

All 64 raw single-frame, causal-stream and independent causal-flip predictions
were produced successfully, strictly loaded from the same official metric-small
checkpoint. VDA_SINGLE subsequently completed all 64 Tracker/Filler poses.

VDA_STREAM failed inside native correlation-volume concatenation with
`CUDA driver error: device not ready`. The last MotionFilter receipt is index29,
RGB1687, 23 keyframes; this does not certify completion of that frontend frame.
No complete stream trajectory exists, so no stream accuracy score is reported.
This exception is not an OOM diagnosis or evidence of VDA algorithm failure.
The driver/WSL/resource root cause is unestablished. A read-only inspection of
recent Windows System events found no matching display/power/WHEA event.

The serial launcher returned nonzero and stopped. VDA_TTA and VDA_UNIFORM were
not started. All raw predictions and partial Tracker evidence are retained.
No model workload was retried, no driver was changed, and no machine or WSL
instance was restarted. A new separately approved attempt would be needed to
complete those comparisons; there is no automatic expansion in this delivery.
