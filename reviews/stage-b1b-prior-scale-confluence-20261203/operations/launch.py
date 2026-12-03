"""Run frozen upstream with task-local RGB/prior/telemetry adapters; no GT."""
import argparse
import hashlib
import importlib.util
import json
import os
import runpy
import sys
import time
from pathlib import Path
from protocol import NEW_ARMS, CONFLUENCE, SAFEP1

HERE = Path(__file__).resolve().parent
HIST = Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912')
SCRATCH = Path('/root/STAGE_B1B_PRIOR_SCALE_CONFLUENCE_20261203_scratch')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def main():
    import gt_guard
    gt_guard.install()
    p=argparse.ArgumentParser();p.add_argument('--sequence',required=True)
    p.add_argument('--arm',choices=NEW_ARMS,required=True)
    p.add_argument('--config',required=True);p.add_argument('--telemetry',required=True)
    a=p.parse_args();out=Path(a.telemetry);out.mkdir(parents=True,exist_ok=True)
    os.chdir(HIST/'source');sys.path.insert(0,str(HIST/'source'))
    sys.path.insert(0,str(Path('/root/STAGE2A_BA_PRIOR_CANARY_20261202_scratch/assets/deps')))
    import torch
    import cv2
    import numpy as np
    cv2.setNumThreads(2);torch.set_num_threads(4)
    meta=next(s for s in json.loads((HERE/'INPUTS_FROZEN.json').read_text())['sequences'] if s['sequence']==a.sequence)
    def log(name,row):
        with (out/name).open('a') as f:f.write(json.dumps(dict(wall_time=time.time(),**row),allow_nan=False)+'\n')
    import yaml
    run_cfg=yaml.safe_load(Path(a.config).read_text())
    run_seed=run_cfg['setup_seed']
    assert run_seed in (43,44,45) and os.environ['PYTHONHASHSEED']==str(run_seed)
    assert os.environ['GAMECAM_SINGLE_PROCESS_TRACKING']=='1'
    log('SEED_CONFIG_RECEIPT.jsonl',dict(setup_seed=run_seed,
        PYTHONHASHSEED=os.environ['PYTHONHASHSEED'],tracking_buffer=run_cfg['tracking']['buffer'],
        config_sha256=sha(a.config),single_process_tracking=True))
    # Reuse the audited native cache/FiT3D compatibility functions, not its E1 hook.
    spec=importlib.util.spec_from_file_location('frozen_launcher',HERE/'frozen_launcher.py')
    frozen=importlib.util.module_from_spec(spec);spec.loader.exec_module(frozen)
    frozen.offline_cache();frozen.native_fit3d()
    from src.utils import datasets
    class FrozenRGB(datasets.RGB_NoPose):
        def __init__(self,cfg,device='cuda:0'):
            datasets.BaseDataset.__init__(self,cfg,device)
            self.color_paths=[str(Path(self.input_folder)/r['file']) for r in meta['images']]
            self.n_img=len(self.color_paths);self.poses=None;self.depth_paths=None
            assert cfg['stride']==1 and cfg['max_frames']==-1
            assert np.array_equal(self.get_intrinsic().numpy(),np.asarray(meta['K_out'],np.float32))
            log('DATASET_RECEIPT.jsonl',dict(frames=self.n_img,hw=meta['hw'],K_out=self.get_intrinsic().tolist(),GT_pose_read=False,preprocessed_pixels='PNG bitwise verified; no repeated image transforms'))
        def get_color(self,index):
            path=Path(self.color_paths[index]);rgb=cv2.imread(str(path),cv2.IMREAD_COLOR)[:,:,::-1].copy()
            assert list(rgb.shape[:2])==meta['hw']
            assert hashlib.sha256(rgb.tobytes()).hexdigest()==meta['images'][index]['rgb_sha256']
            return torch.from_numpy(rgb).float().permute(2,0,1).unsqueeze(0)/255.
        def __getitem__(self,index):
            return index,self.get_color(index),torch.zeros(meta['hw']),None
        def get_color_full_resol(self,index):
            raise RuntimeError('Unexpected full-resolution feature path; frozen protocol requires this disabled')
    # Retain original dataset names/configs; the class is an RGB_NoPose subclass,
    # so upstream evaluation naturally skips all GT reads.
    datasets.dataset_dict[meta['config']['dataset']]=FrozenRGB
    import b1_depth_adapter,observer,online_prior
    context={'sequence_meta':meta}
    b1_depth_adapter.install(a.arm,context,log,out)
    from src.depth_video import DepthVideo
    import droid_backends
    original_native_ba=DepthVideo.ba;original_cuda_ba=droid_backends.ba;original_profiler=sys.getprofile()
    probe=None
    if os.environ.get('B1B_CONTRACT_PROBE')=='1':
        from probe_contract import Probe
        probe=Probe(out)
    installed=online_prior.install(a.arm,context,log,probe)
    if a.arm==CONFLUENCE:
        from ba_adapter import make_backend
        from src.slam import SLAM
        from src.backend import Backend
        from src.utils.Printer import FontColor
        SLAM.backend=make_backend(Backend,torch.cuda.empty_cache,FontColor.TRACKER,
            SAFEP1,context,log,original_native_ba,original_cuda_ba)
    else:
        import parent_final_audit
        parent_final_audit.install(context,log)
    settings=json.loads((HERE/'GEOMETRY_SUPPORT.json').read_text())
    observer.install(a.arm,out,context,log,None,settings)
    assert DepthVideo.ba is installed and droid_backends.ba is original_cuda_ba
    log('ENTRY_POINT_IDENTITY.jsonl',dict(event='BEFORE_RUN',DepthVideo_ba_replaced=True,droid_backends_ba_replaced=False))
    import droid_backends
    expected='6dcf8de36cadc2174023b649b026f04e61b1231420d98763cc5aa3b294a91c3e'
    assert sha(droid_backends.__file__)==expected
    log('RUNTIME_IDENTITY.jsonl',dict(python=sys.executable,torch=torch.__version__,cuda=torch.version.cuda,extension=str(droid_backends.__file__),extension_sha256=expected,arm=a.arm))
    sys.argv=[str(HIST/'source/run.py'),'--config',a.config]
    runpy.run_path(str(HIST/'source/run.py'),run_name='__main__')
    assert sha(droid_backends.__file__)==expected
    assert DepthVideo.ba is installed and droid_backends.ba is original_cuda_ba
    assert sys.getprofile() is original_profiler
    b1_depth_adapter.save_weights(context,out)
    log('ENTRY_POINT_IDENTITY.jsonl',dict(event='AFTER_RUN',DepthVideo_ba_replaced=True,droid_backends_ba_replaced=False,profiler_restored=True))


if __name__=='__main__':main()
