# A5 + fixed-pose JDSA: 2x2 scale grid follow-up

Only the grid basis changes from 25 to 4 bilinear controls. The existing fixed-pose JDSA/native BA order and all numerical weights remain frozen. Twelve new local 64-frame runs; existing original/A5/5x5 controls are reused without overwriting them. This is a follow-up on observed windows, not a blind test or a full HI-SLAM2 reproduction.
