import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import unittest,sys,types,numpy as np
from sentry_utils import *
from mask_rules import *
sys.path.insert(0,str(ROOT/'upstream/SENTRY/src'))
from sentry_tracking.config import SENTRYConfig
from sentry_tracking.reverse.verifier import _passes_thresholds
class Masks(unittest.TestCase):
    def setUp(self):
        self.p=plan();self.c=SENTRYConfig.from_yaml(ROOT/'upstream/SENTRY/configs/sentry/default.yaml')
        self.s=dict(expected_frames=3,mean_iou=.8,min_iou=.6,coverage=1.)
        self.d=dict(severe_failure={'failure_reason':None},verification=dict(baseline=self.s,candidate=self.s))
    def test_good(self):self.assertTrue(trust(self.d,.8,1.,None,4,self.c)[0])
    def test_early(self):self.assertFalse(trust(self.d,.8,1.,None,2,self.c)[0])
    def test_absent(self):self.assertFalse(trust(self.d,.8,-1.,None,4,self.c)[0])
    def test_low_confidence(self):self.assertFalse(trust(self.d,.3,1.,None,4,self.c)[0])
    def test_nan_confidence(self):self.assertFalse(trust(self.d,float('nan'),1.,None,4,self.c)[0])
    def test_kalman(self):self.assertFalse(trust(self.d,.8,1.,'kalman',4,self.c)[0])
    def test_failure(self):
        self.d['severe_failure']['failure_reason']='empty';self.assertFalse(trust(self.d,.8,1.,None,4,self.c)[0])
    def test_missing_score(self):
        self.s['mean_iou']=None;self.assertFalse(trust(self.d,.8,1.,None,4,self.c)[0])
    def test_official_threshold_equivalence(self):
        for mean in [.3,.65,.8]:
            for low in [.1,.2,.8]:
                for coverage in [.5,.75,1.]:
                    self.s.update(mean_iou=mean,min_iou=low,coverage=coverage)
                    self.assertEqual(trust(self.d,.8,1.,None,4,self.c)[0],_passes_thresholds(self.s,3,self.c))
    def test_grid_origin(self):
        m=np.zeros((360,640),np.uint8);m[0:3,0:3]=1
        h=dict(self.p['history'],erosion_fullres_pixels=0)
        g=grid_mask(m,h);self.assertEqual(g.shape,(45,80));self.assertTrue(g[0,0]);self.assertEqual(g.sum(),1)
    def test_shape_rejected(self):
        with self.assertRaises(ValueError):grid_mask(np.zeros((45,80)),self.p['history'])
    def test_nms_and_max4(self):
        proposals=[]
        for i in range(6):
            m=np.zeros((100,100),bool);m[10:30,i*15:i*15+10]=True
            proposals.append(dict(segmentation=m,predicted_iou=.9,stability_score=.99))
        proposals.append(proposals[0].copy());chosen=select(proposals,self.p['sam'])
        self.assertEqual(len(chosen),4);self.assertEqual([r['proposal_index'] for r in chosen],[0,1,2,3])
    def test_background_excluded(self):
        a=dict(segmentation=np.ones((100,100),bool),predicted_iou=.99,stability_score=.99)
        self.assertEqual(select([a],self.p['sam']),[])
if __name__=='__main__':
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    import torch
    write(ROOT/'results/MASK_CPU_TESTS.json',dict(status='PASS' if r.wasSuccessful() else 'FAIL',tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),CUDA_initialized=torch.cuda.is_initialized()))
    raise SystemExit(not r.wasSuccessful())
