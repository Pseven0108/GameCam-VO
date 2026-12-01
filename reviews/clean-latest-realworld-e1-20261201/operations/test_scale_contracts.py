"""Tests that causal output is a delayed emission stream, not final BA output."""
import unittest
import numpy as np
from test_contracts import event
from part2_scale import causal,uniform
from score_part2 import metric

def emissions(n=30):
 poses=np.repeat(np.eye(4)[None],n,axis=0);poses[:,0,3]=np.arange(n)
 return dict(timestamps=np.arange(n),emitted_at=np.arange(n),c2w=poses)

class CausalTest(unittest.TestCase):
 def test_initialization_delays_history_without_rewriting_native(self):
  original=emissions();before=original['c2w'].copy()
  out,trace,terminal=causal([event(10,.5),event(11,2)],original,30)
  np.testing.assert_array_equal(original['c2w'],before)
  np.testing.assert_allclose(out['c2w'][:,0,3],2*np.arange(30))
  self.assertTrue(np.all(out['emitted_at']>=out['raw_emitted_at']))
  self.assertEqual(out['emitted_at'][0],11);self.assertEqual(terminal,2)
  self.assertEqual(trace[0]['action'],'SKIP_PHASE_SWITCH_FIRST_EVENT')
 def test_rejected_windows_do_not_change_scales(self):
  out,trace,s=causal([event(10),event(11,2),event(12,.1,1)],emissions(),30)
  np.testing.assert_allclose(out['scale'],2);self.assertEqual(s,2)
 def test_scale_changes_only_new_increments(self):
  out,trace,s=causal([event(10),event(11,2),event(20,3)],emissions(),30)
  self.assertEqual(out['c2w'][19,0,3],38);self.assertAlmostEqual(out['c2w'][20,0,3],41)
  np.testing.assert_array_equal(out['c2w'][:,:3,:3],emissions()['c2w'][:,:3,:3])
 def test_duplicate_observation_rejected(self):
  with self.assertRaises(ValueError):causal([event(10),event(10)],emissions(),30)
 def test_future_emission_rejected(self):
  e=emissions();e['emitted_at'][-1]=30
  with self.assertRaises(ValueError):causal([event(10)],e,30)
 def test_unsupported_is_explicit_raw_fallback(self):
  e=emissions();out,trace,s=causal([event(10),event(11,2,1)],e,30)
  np.testing.assert_array_equal(out['c2w'],e['c2w']);self.assertEqual(s,1)
  self.assertTrue(np.all(out['emitted_at']==29))

class MetricTest(unittest.TestCase):
 def test_uniform_scale_preserves_sim3_shape_not_se3(self):
  e=emissions(40);gt=e['c2w'];gt[:,1,3]=np.sin(np.arange(40)*.2);gt[:,2,3]=np.cos(np.arange(40)*.3)
  ref=dict(times=np.arange(40),gt=gt,gt_rgb_indices=np.arange(40),raw_gt_sha256='SYNTHETIC')
  pred=uniform(gt,2);r,_=metric('synthetic','RAW','FINAL',e['timestamps'],pred,ref)
  self.assertGreater(r['se3_ate_rmse_m'],1);self.assertLess(r['sim3_ate_rmse_m'],1e-12)
  self.assertAlmostEqual(r['alignment_scale'],.5);self.assertAlmostEqual(r['raw_path_ratio'],2)
  self.assertGreater(r['raw_rpe1_input_rgb_translation_rmse_m'],.5)
 def test_missing_rgb_support_is_not_filled(self):
  e=emissions(40);gt=e['c2w'];gt[:,1,3]=np.sin(np.arange(40)*.2)
  ref=dict(times=np.arange(40),gt=gt,gt_rgb_indices=np.arange(40),raw_gt_sha256='SYNTHETIC')
  ts=np.arange(0,40,2);r,_=metric('synthetic','RAW','ONLINE',ts,gt[ts],ref)
  self.assertEqual(r['gt_matched_pose_count'],20);self.assertEqual(r['raw_rpe1_input_rgb_pairs'],0)
  self.assertEqual(r['raw_rpe15_input_rgb_pairs'],0);self.assertEqual(r['pose_coverage'],.5)

if __name__=='__main__':unittest.main(verbosity=2)
