import copy,importlib.util,json,math,sys,tempfile,types,unittest,os
from pathlib import Path
import numpy as np
from clean_latest import CleanLatest,THRESHOLD

def event(t,scale=2.,mad=0.):
 return dict(input_timestamp=t,settled_timestamps=list(range(5)),excluded_current_candidate=True,observation=dict(status='ESTIMATED',admitted_frames=5,between_frame_log_mad=mad),per_keyframe=[dict(index=i,admitted=True,log_scale=math.log(scale)) for i in range(5)])
class FilterTest(unittest.TestCase):
 def test_skip_first(self):
  f=CleanLatest();self.assertEqual(f.update(event(10,.5)),'SKIP_PHASE_SWITCH_FIRST_EVENT');self.assertFalse(f.history);self.assertIsNone(f.state)
 def test_gate_initialization(self):
  f=CleanLatest();f.update(event(10));f.update(event(11,.5,THRESHOLD+1e-8));self.assertFalse(f.history);self.assertIsNone(f.state)
 def test_clean_init_latest_overwrite(self):
  f=CleanLatest();f.update(event(10,.5));f.update(event(11,2));f.update(event(12,3));self.assertAlmostEqual(math.exp(f.state),3);self.assertEqual(len(f.history),5)
 def test_rejected_window_never_poisons_history(self):
  f=CleanLatest();f.update(event(10));f.update(event(11,2));old=copy.deepcopy(f.history);f.update(event(12,.1,1));self.assertEqual(old,f.history);self.assertAlmostEqual(math.exp(f.state),2)
 def test_boundary_inclusive(self):
  f=CleanLatest();f.update(event(10));f.update(event(11,2,THRESHOLD));self.assertIsNotNone(f.state)
 def test_no_future(self):
  f=CleanLatest();f.update(event(10));bad=event(11);bad['settled_timestamps']=[11]
  with self.assertRaises(ValueError):f.update(bad)
 def test_old_frames_do_not_evict_newest(self):
  f=CleanLatest(capacity=5);f.update(event(10));f.update(event(11))
  e=event(20);e['settled_timestamps']=list(range(10,15))
  for i,r in enumerate(e['per_keyframe']):r['index']=10+i
  f.update(e);f.update(event(21,3));self.assertEqual(list(f.history),list(range(10,15)))
 def test_duplicate_time_rejected(self):
  f=CleanLatest();f.update(event(10))
  with self.assertRaises(ValueError):f.update(event(10))

class Tensor:
 def __init__(self,x):self.x=np.asarray(x)
 def __getitem__(self,s):return Tensor(self.x[s])
 def detach(self):return self
 def cpu(self):return self
 def numpy(self):return self.x

class NativeStageTest(unittest.TestCase):
 def test_native_stage_restore_and_error(self):
  import e1_observer
  saved=dict(sys.modules);oldenv=os.environ.get('GAMECAM_ARM_RECEIPT')
  with tempfile.TemporaryDirectory() as d:
   os.environ['GAMECAM_ARM_RECEIPT']=str(Path(d)/'receipt.json')
   class Video:
    def __init__(self):
     self.counter=types.SimpleNamespace(value=0);self.metric_depth_reg=True
     self.timestamp=Tensor([]);self.poses=Tensor(np.zeros((0,7)));self.disps=Tensor(np.zeros((0,2,2)));self.intrinsics=Tensor(np.zeros((0,4)))
    def ba(self,motion_only=False,enable_update_uncer=True,enable_udba=True):return self.metric_depth_reg,enable_update_uncer,enable_udba
   class Front:
    def __init__(self):self.video=Video();self.is_initialized=False;self.fail=False
    def __call__(self):
     if self.fail:raise RuntimeError('synthetic native failure')
     return self.video.ba()
    def initialize_second_stage(self):return self.video.ba()
   class Tracker:
    def run(self,stream):return None
   class Slam:
    def backend(self):return None
   class Motion:
    def track(self,tstamp,image,intrinsics=None):return None
   class Filler:
    def __call__(self):return None
   modules={'src.frontend':('Frontend',Front),'src.tracker':('Tracker',Tracker),'src.depth_video':('DepthVideo',Video),'src.slam':('SLAM',Slam),'src.motion_filter':('MotionFilter',Motion),'src.trajectory_filler':('PoseTrajectoryFiller',Filler)}
   try:
    for name,(attr,cls) in modules.items():m=types.ModuleType(name);setattr(m,attr,cls);sys.modules[name]=m
    storage=types.ModuleType('storage_io');storage.save_video_npz=lambda *a,**k:None;sys.modules['storage_io']=storage
    # Do not retain the synthetic atexit callback after its test directory ends.
    import atexit
    register=atexit.register;atexit.register=lambda f:None
    try:e1_observer.install()
    finally:atexit.register=register
    f=Front();self.assertEqual(f(),(True,True,True));f.is_initialized=True
    self.assertEqual(f(),(False,True,True));self.assertTrue(f.video.metric_depth_reg)
    self.assertEqual(f.initialize_second_stage(),(True,True,True));f.fail=True
    with self.assertRaises(RuntimeError):f()
    self.assertTrue(f.video.metric_depth_reg)
    with self.assertRaises(RuntimeError):Video().ba()
   finally:
    for name in (*modules,'storage_io'):
     if name in saved:sys.modules[name]=saved[name]
     else:sys.modules.pop(name,None)
    if oldenv is None:os.environ.pop('GAMECAM_ARM_RECEIPT',None)
    else:os.environ['GAMECAM_ARM_RECEIPT']=oldenv

if __name__=='__main__':unittest.main(verbosity=2)
