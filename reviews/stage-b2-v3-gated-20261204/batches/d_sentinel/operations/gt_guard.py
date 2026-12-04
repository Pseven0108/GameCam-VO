"""Reject GT reads inside prediction processes without inspecting GT assets."""
import os
import sys
from pathlib import Path


def install():
    def audit(event, args):
        if event != 'open' or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        name = os.fsdecode(args[0]).replace('\\', '/').lower().split('/')[-1]
        mode = args[1] if len(args) > 1 else 'r'
        flags = args[2] if len(args) > 2 else 0
        reading = ('r' in mode or '+' in mode) if isinstance(mode, str) else (not isinstance(flags, int) or flags & os.O_ACCMODE != os.O_WRONLY)
        prohibited = (name in ('offline_gt.npz', 'groundtruth.txt', 'gt_poses.txt') or
                      name.startswith(('traj_gt', 'score_stage2', 'evaluate_canary', 'score_part2')))
        if reading and prohibited:
            raise RuntimeError('Prediction-process GT/scorer read blocked: '+name)
    sys.addaudithook(audit)
