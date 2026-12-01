"""CPU checks of conversion, clipping order, actual upstream binding and K."""
import ast
import json
import unittest
from pathlib import Path
import numpy as np
import torch
from prior_adapter import effective_focal,camera_matrix,restore_metric_depth
from observer import c2w
from control import HERE,write


class Checks(unittest.TestCase):
    def test_focal_and_output_shapes(self):
        for hw,k in [((360,480),[277,280,233,176]),((384,512),[442,449,256,198]),((360,640),[460,460,320,180])]:
            self.assertAlmostEqual(effective_focal(hw,np.array(k)),k[0]*min(616/hw[0],1064/hw[1]))
            kp=np.array([[[420.,0,200],[0,450.,150],[0,0,1]]],np.float32)
            depth,focal,ratio=restore_metric_depth(np.ones((18,24),np.float32)*2,kp,hw)
            self.assertEqual(depth.shape,hw);self.assertEqual(focal,435.)
            self.assertTrue(np.allclose(depth,2.9));self.assertEqual(ratio,0.)
            self.assertTrue(np.array_equal(camera_matrix(k)[[0,1],[2,2]],k[2:]))
    def test_invalid_depth_is_rejected(self):
        for x in [np.nan,np.inf,0,-1]:
            with self.assertRaises(ValueError):restore_metric_depth(np.full((2,2),x,np.float32),np.eye(3)[None]*300,(384,512))
    def test_native_conversion_precedes_clamp(self):
        # Execute the actual upstream function with a constant canonical model.
        # Cropping/padding/normalization/interpolation stay in the native code.
        path=HERE/'source_reference/src/utils/mono_priors/metric_depth_estimators.py'
        tree=ast.parse(path.read_text(encoding='utf-8'));fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='_predict_metric3d_depth')
        from torchvision import transforms
        from torchvision.transforms import functional as TF
        import torch.nn.functional as F
        ns=dict(torch=torch,Dict=dict,transforms=transforms,TF=TF,F=F)
        exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),ns)
        class Model:
            def inference(self,payload):return torch.full((1,1,616,1064),800.),None,None
        image=torch.ones((1,3,360,480));old=ns['_predict_metric3d_depth'](Model(),image,{'cam':{'fx':1000}},'cpu')
        new=ns['_predict_metric3d_depth'](Model(),image,{'cam':{'fx':200}},'cpu')
        self.assertTrue(torch.allclose(old,torch.full_like(old,300)))
        self.assertTrue(torch.allclose(new,torch.full_like(new,160),atol=.01))
        self.assertFalse(torch.allclose(new,old*.2))
    def test_cuda_parameter_binding(self):
        src=(HERE/'source_reference/src/depth_video.py').read_text(encoding='utf-8')
        self.assertEqual(src.count('droid_backends.ba('),2)
        prior="['gamma_prior']";depth="['gamma_depth']";data="['gamma_data']"
        self.assertEqual(src.count(prior),2);self.assertEqual(src.count(depth),2)
        self.assertEqual(src.count(data),2)
        for call in src.split('droid_backends.ba(')[1:]:
            self.assertLess(call.index(data),call.index(prior))
            self.assertLess(call.index(prior),call.index(depth))
    def test_pose_direction(self):
        w2c=np.array([[1.,2.,3.,0,0,0,1]])
        self.assertTrue(np.allclose(c2w(w2c)[0,:3,3],[-1,-2,-3]))
    def test_frozen_original_config(self):
        m=json.loads((HERE/'INPUTS_FROZEN.json').read_text())
        self.assertEqual(m['total_frames'],4907)
        self.assertEqual(sum(s['stage1_pixel_matches'] for s in m['sequences']),1365)
        for s in m['sequences']:
            c=s['config'];self.assertFalse(c['tracking']['frontend']['enable_online_ba'])
            self.assertFalse(c['mapping']['full_resolution'])
            self.assertFalse(c['traj_filler']['use_dino_features'])


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    write(HERE/'CPU_ADAPTER_CHECKS.json',dict(tests=result.testsRun,passed=result.wasSuccessful(),failures=len(result.failures),errors=len(result.errors),device='CPU',cuda_initialized=torch.cuda.is_initialized()))
    raise SystemExit(0 if result.wasSuccessful() else 1)
