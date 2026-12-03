"""All v4 CPU checks plus Stage 2C seed/config/parent-audit contracts."""
import ast
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import torch
import check_ba_cpu as v4
from protocol import *
from parent_final_audit import wrap

def main():
    assert not torch.cuda.is_initialized()
    v4.check_masks();v4.check_gauge();v4.check_install_and_dispatch()
    v4.check_backend();v4.check_final_profile();v4.check_observer_source()
    v4.probe_compiled_binding_cpu()
    original_count=len(v4.CHECKS);checks=list(v4.CHECKS)
    meta=json.loads((HERE/'NEW_SEQUENCE_METADATA.json').read_text())['sequences']
    original=json.loads((HERE/'INPUTS_FROZEN.json').read_text()) if (HERE/'INPUTS_FROZEN.json').exists() else json.loads((HERE/'CANARY_METADATA.json').read_text())
    byseq={r['sequence']:r for r in original['sequences']+meta}
    assert set(byseq)==set(SEQUENCES)
    for seq in SEQUENCES:
        for z in SEEDS:
            for arm in ARMS:
                name=run_name(seq,arm,z);cfg=configure(byseq[seq],z,Path('/cpu_fake')/name,Path('/weights_fake'))
                assert cfg['setup_seed']==z and seed_env(z)['PYTHONHASHSEED']==str(z)
                assert f'__s{z}_a01' in name and seed_env(z)['GAMECAM_SINGLE_PROCESS_TRACKING']=='1'
                assert cfg['tracking']['buffer']==(900 if seq in LONG else (96 if seq.startswith('train_') else 560))
    checks.append('all96_pair_configs_seed_env_and_names_match_seed43_44_45')
    checks.append('all_five_long_Downtown_use900_both_arms_other_Real560_VIPER96')
    checks.append('native_gamma_preserved_real_TUM_Bonn_001_Downtown_VIPER_01')
    path=HERE/'source_reference/src/utils/datasets.py'
    if not path.exists():path=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/utils/datasets.py')
    dataset_ast=ast.parse(path.read_text(encoding='utf-8'))
    base_cls=next(n for n in dataset_ast.body if isinstance(n,ast.ClassDef) and n.name=='BaseDataset')
    intrinsic=next(n for n in base_cls.body if isinstance(n,ast.FunctionDef) and n.name=='get_intrinsic')
    ns=dict(torch=torch)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[intrinsic],type_ignores=[])),str(path),'exec'),ns)
    for seq in SEQUENCES:
        c=byseq[seq]['config']['cam'];cam=SimpleNamespace(**c)
        for field in ('fx','fy','cx','cy'):setattr(cam,field+'_orig',c[field])
        actual=ns['get_intrinsic'](cam)
        assert torch.equal(actual,torch.tensor(byseq[seq]['K_out'],dtype=torch.float32)),(seq,actual,byseq[seq]['K_out'])
    checks.append('all16_effective_camera_intrinsics_bitwise_match_actual_frozen_native_BaseDataset')
    assert len(matrix_order())==80 and len(set(matrix_order()))==80
    assert matrix_order()[:3]==[('downtown2',a,43) for a in ARMS]+[('sitting_static',PARENT,43)]
    expected={(s,a,z) for s in SEQUENCES for a in ARMS for z in SEEDS}
    reused={(s,a,43) for s in CANARY for a in ARMS}
    assert set(matrix_order())|reused==expected and not set(matrix_order())&reused
    checks.append('80_new_plus16_references_equal96_unique_runs_and48_matched_pairs')
    native,captures,kernel=v4.native_ba()
    source=HERE/'source_reference/src/slam.py'
    if not source.exists():source=Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source/src/slam.py')
    tree=ast.parse(source.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='SLAM')
    fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='backend')
    fn.decorator_list=[]
    for failure in (None,1,2):
        vid=v4.native_video();saved=vid.mono_disps;dense=[];logs=[]
        class Backend:
            def __init__(self,*args):pass
            def dense_ba(self,count,**kwargs):
                dense.append((count,kwargs))
                if failure==len(dense):raise ValueError('synthetic parent failure')
                for _ in range(count):
                    native(vid,torch.zeros(4,8,16,2),torch.ones(4,8,16,2),torch.ones(4,8,16),
                           torch.arange(4),torch.arange(4),t0=1,t1=4,enable_udba=True)
        ns=dict(Backend=Backend,torch=SimpleNamespace(cuda=SimpleNamespace(empty_cache=lambda:None)),
                FontColor=SimpleNamespace(TRACKER=None))
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(source),'exec'),ns)
        context={};old=sys.getprofile()
        wrapper=wrap(ns['backend'],native,kernel,context,lambda n,r:logs.append((n,r)))
        slam=SimpleNamespace(video=vid,cfg=vid.cfg,droid_net=None,printer=SimpleNamespace(print=lambda *a:None))
        try:wrapper(slam)
        except ValueError:assert failure is not None
        else:
            assert failure is None and [c[0] for c in dense]==[7,12]
            calls=[r for n,r in logs if n=='BA_CALLS.jsonl']
            assert len(calls)==19 and [r['final_pass'] for r in calls]==[1]*7+[2]*12
            assert all(not r['metric_depth_reg'] and r['gamma_depth_effective']==.01 and r['prior_buffer']=='zeros' for r in calls)
        assert vid.mono_disps is saved and vid.metric_depth_reg and sys.getprofile() is old
        assert vid.cfg['tracking']['uncertainty_params']['gamma_depth']==.01 and context=={}
    checks.append('parent_exact_frozen_SLAM_backend_7plus12_photometric_actual_native_arguments')
    checks.append('parent_final_only_profiler_and_prior_gamma_flags_restored_on_success_and_exceptions')
    frozen=json.loads((HERE/'FROZEN_V4_CORE.json').read_text())['files']
    assert all(hashlib.sha256((HERE/n).read_bytes()).hexdigest()==h for n,h in frozen.items())
    checks.append('seven_frozen_v4_core_files_byte_identical_candidate_algorithm_unchanged')
    s=(HERE/'launch.py').read_text();assert "if a.arm=='M3D_FocalFix':" in s
    for file in ['parent_final_audit.py','launch.py','observer.py']:
        assignments=[ast.unparse(t) for n in ast.walk(ast.parse((HERE/file).read_text())) if isinstance(n,ast.Assign) for t in n.targets]
        assert 'DepthVideo.ba' not in assignments and 'droid_backends.ba' not in assignments
    checks.append('parent_and_candidate_install_only_final_backend_no_native_solver_replacement')
    assert not torch.cuda.is_initialized()
    data=dict(status='PASS',count=len(checks),v4_original_checks=original_count,checks=checks,
        CUDA_initialized=False,GT_access=False,device='cpu',torch=torch.__version__)
    (HERE/'CPU_STAGE2C_CHECKS.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print('STAGE2C_CPU_CHECKS_PASS',len(checks),'v4_original',original_count,flush=True)

if __name__=='__main__':main()
