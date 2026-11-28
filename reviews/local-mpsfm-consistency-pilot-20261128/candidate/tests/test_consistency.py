import sys,pathlib,unittest
import torch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'src'))
from consistency import project,pair_evidence,past_pairs,strength_for_state

class Tests(unittest.TestCase):
    def setUp(self):
        self.d=torch.ones(8,12,dtype=torch.float64);self.T=torch.eye(4,dtype=torch.float64)
        self.K=torch.tensor([10.,10.,5.,3.],dtype=torch.float64)
    def state(self,mono):
        return strength_for_state(torch.stack([self.d]*3),torch.stack(mono),torch.stack([self.T]*3),
            self.K,[2,2],[0,1],[0,1,2],[2])
    def test_identity_projection(self):
        grid,dp,v=project(self.d,self.T,self.T,self.K)
        self.assertTrue(torch.allclose(dp,self.d));self.assertTrue(v.all())
    def test_consistent(self):
        g,p=self.state([self.d]*3);self.assertTrue(torch.equal(g,torch.ones_like(g)))
        self.assertEqual(p[0]['attenuated_pixels'],0)
    def test_two_view_conflict(self):
        g,p=self.state([self.d,self.d,self.d*2]);self.assertTrue(torch.equal(g[2],self.d*.5))
    def test_single_conflict_is_not_enough(self):
        g,p=self.state([self.d,self.d*2,self.d*2]);self.assertTrue(torch.equal(g[2],self.d))
    def test_missing_evidence_identity(self):
        c,b,p=pair_evidence(self.d,self.d,self.d,self.d*0,self.T,self.T,self.K)
        self.assertEqual(int(c.sum()),0);self.assertEqual(int(b.sum()),0)
    def test_occlusion_is_not_bad_prior(self):
        c,b,p=pair_evidence(self.d,self.d*2,self.d,self.d*3,self.T,self.T,self.K)
        self.assertGreater(p['occluded'],0);self.assertEqual(int(c.sum()),0)
    def test_geometry_ambiguity_fallback(self):
        c,b,p=pair_evidence(self.d*2,self.d,self.d,self.d*3,self.T,self.T,self.K)
        self.assertEqual(int(c.sum()),0)
    def test_common_map_gauge(self):
        c,b,p=pair_evidence(self.d,self.d,self.d*2,self.d,self.T,self.T,self.K)
        c2,b2,_=pair_evidence(self.d/7,self.d/7,self.d*2,self.d,self.T,self.T,self.K)
        self.assertTrue(torch.equal(c,c2));self.assertTrue(torch.equal(b,b2))
    def test_translation_projection(self):
        T=self.T.clone();T[0,3]=.1
        g,d,v=project(self.d,self.T,T,self.K)
        # A one-pixel camera-coordinate translation at fx10,z1.
        self.assertAlmostEqual(float(g[0,3,4,0]),2*5/11-1)
    def test_translated_gauge(self):
        T=self.T.clone();T[0,3]=.1
        a,dp,v=project(self.d,self.T,T,self.K);T[0,3]*=7
        b,dp2,v2=project(self.d/7,self.T,T,self.K)
        self.assertTrue(torch.allclose(a,b));self.assertTrue(torch.allclose(dp/7,dp2))
    def test_future_excluded(self):self.assertEqual(past_pairs([2,2,2],[0,1,3],[0,1,2,3],2),[1,0])
    def test_maximum_gap(self):self.assertEqual(past_pairs([2,2],[0,1],[0,20,21],2),[1])
    def test_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):past_pairs([2],[0],[0,0,2],2)
    def test_input_unchanged(self):
        before=self.d.clone();self.state([self.d]*3);self.assertTrue(torch.equal(before,self.d))
    def test_nonfinite_rejected(self):
        x=torch.stack([self.d]*3);x[0,0,0]=float('nan')
        with self.assertRaises(ValueError):strength_for_state(x,x,torch.stack([self.T]*3),self.K,[],[],[0,1,2],[2])
    def test_bounds_and_floor(self):
        g,_=self.state([self.d,self.d,self.d*2]);self.assertGreaterEqual(float(g.min()),.5);self.assertLessEqual(float(g.max()),1.)

if __name__=='__main__':unittest.main(verbosity=2)
