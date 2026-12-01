"""Synthetic checks of scoring formulas; no GT or experimental result reads."""
import sys
import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from control import HERE,write
sys.path.insert(0,str(HERE.parent.parent))
sys.path.insert(0,str(HERE.parent/'CLEAN_LATEST_REALWORLD_E1_20261201'))
from gamecam_vo.evaluation import evaluate
from evaluate_canary import raw_rpe


def poses():
    t=np.linspace(0,2,40);p=np.repeat(np.eye(4)[None],len(t),axis=0)
    p[:,:3,3]=np.c_[t,np.sin(t),.1*np.cos(t*2)]
    p[:,:3,:3]=Rotation.from_rotvec(np.c_[t*.03,t*.02,t*.1]).as_matrix()
    return p


class Checks(unittest.TestCase):
    def test_scale_does_not_disappear_in_SE3(self):
        gt=poses();pred=gt.copy();pred[:,:3,3]*=2
        rows,_=evaluate(np.arange(len(gt)),gt,np.arange(len(gt)),pred,tolerance=0,time_axis='frame_index')
        r={x['alignment']:x for x in rows}
        self.assertGreater(r['SE3']['ATE_RMSE'],.1)
        self.assertLess(r['Sim3']['ATE_RMSE'],1e-12)
        self.assertAlmostEqual(r['Sim3']['alignment_scale'],.5)
        self.assertGreater(raw_rpe(gt,pred,[(0,1),(3,18)])['translation_rmse_m'],0)
    def test_global_gauge_leaves_raw_motion_unchanged(self):
        gt=poses();g=np.eye(4);g[:3,:3]=Rotation.from_euler('xyz',[.2,-.4,.7]).as_matrix();g[:3,3]=[3,5,-4]
        pred=g@gt;rows,_=evaluate(np.arange(len(gt)),gt,np.arange(len(gt)),pred,tolerance=0)
        self.assertLess(rows[0]['ATE_RMSE'],1e-12)
        r=raw_rpe(gt,pred,[(0,1),(3,18)]);self.assertLess(r['translation_rmse_m'],1e-12);self.assertLess(r['rotation_rmse_deg'],1e-10)
    def test_fixed_frame_lag_does_not_bridge_missing_frames(self):
        ids=np.array([0,2,3,7,15,17,18]);lookup={int(t):i for i,t in enumerate(ids)}
        lag1=[(j,lookup[int(t)+1]) for j,t in enumerate(ids) if int(t)+1 in lookup]
        lag15=[(j,lookup[int(t)+15]) for j,t in enumerate(ids) if int(t)+15 in lookup]
        self.assertEqual(len(lag1),2);self.assertEqual(len(lag15),3)


if __name__=='__main__':
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    write(HERE/'CPU_SCORER_CHECKS.json',dict(tests=r.testsRun,passed=r.wasSuccessful(),GT_read=False,device='CPU'))
    raise SystemExit(0 if r.wasSuccessful() else 1)
