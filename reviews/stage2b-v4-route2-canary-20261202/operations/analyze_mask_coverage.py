"""Post-seal CPU counterfactual: only the log-agreement threshold differs."""
import csv
import hashlib
import importlib.util
import json
import time
from pathlib import Path
import numpy as np
import torch
from control import HERE,write
from ba_adapter import clean_static


def main():
    assert not torch.cuda.is_initialized()
    post=json.loads((HERE/'POST_SEAL_RECHECK.json').read_text(encoding='utf-8'))
    assert post['status']=='PASS'
    old=HERE.parent/'STAGE2B_V3_ROUTE2_CANARY_20261202'
    path=old/'ba_adapter.py'
    expected=json.loads((old/'RUNTIME_DEPLOYMENT.json').read_text())['files']['ba_adapter.py']['sha256']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected
    spec=importlib.util.spec_from_file_location('frozen_v3_static_mask',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    result=[];torch.set_num_threads(2)
    for folder in sorted((HERE/'received').iterdir()):
        if not (folder/'DELIVERY_VERIFIED.json').exists():continue
        attempt=json.loads((folder/'attempt.json').read_text(encoding='utf-8'))
        path=folder/'telemetry/pre_final_ba_state.npz'
        with np.load(path,allow_pickle=False) as z:
            m=torch.from_numpy(z['mono_disps_low'].copy())
            d=torch.from_numpy(z['disps'].copy())
            u=torch.from_numpy(z['uncertainties'].copy())
        mask_old,stats_old=module.clean_static(m,d,u)
        mask_new,stats_new=clean_static(m,d,u)
        actual=attempt['validation']['final_scale_diagnostic']['pass1_px_kept']
        static=stats_new['static_px']
        result.append(dict(sequence=attempt['sequence'],arm=attempt['arm'],
            old_threshold=.50,new_threshold=1.25,
            old_kept_pixels=int(mask_old.sum()),new_kept_pixels=int(mask_new.sum()),
            restored_pixels=int((mask_new & ~mask_old).sum()),removed_pixels=int((mask_old & ~mask_new).sum()),
            static_candidates=static,old_static_retained_fraction=int(mask_old.sum())/max(1,static),
            new_static_retained_fraction=int(mask_new.sum())/max(1,static),
            actual_GPU_kept_pixels=actual,CPU_GPU_kept_difference=int(mask_new.sum())-actual,
            frame_gate_disabled=stats_new['frame_gate_disabled'],sequence_fallback=stats_new['sequence_static_fallback'],
            snapshot_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    out=HERE/'numerical_audit'
    with (out/'MASK_COVERAGE_COUNTERFACTUAL.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    assert len(result)==16 and not torch.cuda.is_initialized()
    write(out/'MASK_COVERAGE_AUDIT.json',dict(status='COMPLETE',runs=16,
        computed_after_prediction_seal=True,GT_inputs_used=False,CUDA_initialized=False,
        trajectory_causality_proven=False,
        interpretation='Same pre-Final tensor snapshot for both masks; isolates classification coverage only, not trajectory effects.',
        v3_function_source_sha256=expected,matrix_seal_sha256=post['seal_sha256'],time=time.time(),per_run=result))
    for r in result:
        if r['sequence'] in ('bonn_crowd','train_010_00245-00308'):
            print(r['sequence'],r['arm'],'restored',r['restored_pixels'],
                'retained',round(r['new_static_retained_fraction'],6),'CPU-GPU',r['CPU_GPU_kept_difference'],flush=True)


if __name__=='__main__':main()
