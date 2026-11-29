"""All eligible A0 local-BA inputs, no result-based selection or native calls.

The serializer retains Tensor storage aliasing, dtype, stride and offsets. Real
capture is dormant until the separately approved native runner installs it.
"""
import hashlib,io,json,os,random,time
from pathlib import Path
import shutil
import numpy as np

NAMES=('poses','disps','intrinsics','mono_disps','targets','weights','uncertainties','temp_y_cdot',
 'dino_feats','affine_weights','eta','ii','jj','t0','t1','iterations','lm','ep','gamma_data','gamma_prior',
 'gamma_depth','lr','weight_decay','motion_only','depth_only','enable_update_uncer','enable_udba',
 'enable_affine_transform','enable_bidirectional_uncer','debug')
MAIN='FRONTEND_MAIN_LOOP_LOCAL_BA'

def eligible(phase,args,metric_depth_reg):
    if len(args)!=30:raise ValueError('Exactly 30 original native arguments required')
    return phase==MAIN and not bool(args[23]) and bool(metric_depth_reg)

def rng_capture():
    import torch
    n=np.random.get_state()
    return dict(python=random.getstate(),numpy=[n[0],n[1].tolist(),n[2],n[3],n[4]],
        torch_cpu=torch.get_rng_state(),torch_cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_initialized() else [])

def rng_restore(state):
    import torch
    random.setstate(state['python']);n=state['numpy'];np.random.set_state((n[0],np.array(n[1],dtype=np.uint32),n[2],n[3],n[4]))
    torch.set_rng_state(state['torch_cpu'].cpu())
    if state['torch_cuda']:torch.cuda.set_rng_state_all([x.cpu() for x in state['torch_cuda']])

def serialized_clone(payload,device='cpu'):
    import torch
    b=io.BytesIO();torch.save(payload,b);b.seek(0)
    return torch.load(b,map_location=device,weights_only=True)

def argument_manifest(args):
    import torch
    rows=[];storages={}
    for name,x in zip(NAMES,args):
        if torch.is_tensor(x):
            storage=x.untyped_storage();key=(str(x.device),storage.data_ptr(),storage.nbytes())
            alias=storages.setdefault(key,len(storages))
            raw=memoryview(x.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy())
            rows.append(dict(name=name,tensor=True,dtype=str(x.dtype),shape=list(x.shape),stride=list(x.stride()),
                storage_offset=x.storage_offset(),storage_bytes=storage.nbytes(),alias_group=alias,
                sha256=hashlib.sha256(raw).hexdigest()))
        else:
            if not isinstance(x,(bool,int,float)):raise ValueError('Unregistered native scalar type')
            rows.append(dict(name=name,tensor=False,value=x,type=type(x).__name__))
    return rows

def storage_budget(payload):
    import torch
    seen=set();total=0
    def visit(x):
        nonlocal total
        if torch.is_tensor(x):
            s=x.untyped_storage();key=(str(x.device),s.data_ptr(),s.nbytes())
            if key not in seen:seen.add(key);total+=s.nbytes()
        elif isinstance(x,dict):
            for v in x.values():visit(v)
        elif isinstance(x,(list,tuple)):
            for v in x:visit(v)
    visit(payload)
    return dict(unique_tensor_storage_bytes=total,conservative_serialization_bytes=total+max(1024**2,total//20),
                safety_free_bytes=10*1024**3)

class SnapshotCollector:
    def __init__(self,root,sequence,seed,minimum_free=10*1024**3,synthetic=False,attempt_id=None):
        if minimum_free<10*1024**3:raise ValueError('10GiB safety floor cannot be lowered')
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.sequence=sequence;self.seed=seed;self.count=0;self.minimum_free=minimum_free;self.synthetic=synthetic
        self.attempt_id=attempt_id or self.root.parents[1].name
        self.cumulative_bytes=0
    def capture(self,phase,args,metric_depth_reg,a5,a7,native_valid,source_metadata):
        if not eligible(phase,args,metric_depth_reg):return None
        from stream_snapshot_io import save_snapshot,load_snapshot,state_manifest,compare_manifests
        if abs(float(args[20])-.01)>1e-12:raise ValueError('Alpha changed')
        started=time.perf_counter();rng=rng_capture()
        record=dict(sequence=self.sequence,seed=self.seed,call=self.count,phase=phase,
            args=tuple(args),a5=a5,a7=a7,native_valid=native_valid,source_metadata=source_metadata,
            rng=rng,synthetic=self.synthetic,attempt_id=self.attempt_id,
            original_U_update_flags=[bool(args[25]),bool(args[26])],complete_native_signature=30)
        budget=storage_budget(record)
        record['argument_manifest']=argument_manifest(args)
        path=self.root/f'local_ba_{self.count:06d}.pt.gcz'
        partial=path.with_suffix(path.suffix+'.partial')
        if path.exists() or partial.exists():raise FileExistsError('Preserve every snapshot attempt')
        from archive_contract import archive_lock,wait_for_archive_space
        task=Path(__file__).resolve().parent
        wait=None if self.synthetic else lambda needed:wait_for_archive_space(task,needed)
        saved=save_snapshot(record,partial,minimum_free=self.minimum_free,wait_for_space=wait,output_reserve=512*1024**2)
        write_finished=time.perf_counter()
        restored=load_snapshot(partial,map_location='cpu',expected=saved)
        if argument_manifest(restored['args'])!=record['argument_manifest']:
            raise ValueError('Restored original30-input manifest mismatch')
        if restored['attempt_id']!=self.attempt_id or restored['call']!=self.count:
            raise ValueError('Restored snapshot attempt/call mismatch')
        compare_manifests(state_manifest(rng),state_manifest(rng_capture()))
        del restored
        original_device_restore=False
        if self.count==0:
            restored=load_snapshot(partial,map_location=None,expected=saved)
            if argument_manifest(restored['args'])!=record['argument_manifest']:
                raise ValueError('Original-device restoration differs')
            original_device_restore=True;del restored
        compare_manifests(state_manifest(rng),state_manifest(rng_capture()))
        if shutil.disk_usage(self.root).free<self.minimum_free+1024**2:
            raise RuntimeError('SNAPSHOT_COMPRESSED_STORAGE_BLOCKED before index commit')
        self.cumulative_bytes+=saved['bytes']
        receipt=dict(sequence=self.sequence,seed=self.seed,call=self.count,path=path.name,
            attempt_id=self.attempt_id,**saved,cumulative_bytes=self.cumulative_bytes,
            snapshot_count=self.count+1,budget=budget,synthetic=self.synthetic,
            original_30_input_hashes=record['argument_manifest'],source_metadata=source_metadata,
            observer_wall_seconds=time.perf_counter()-started,
            stream_write_and_manifest_seconds=write_finished-started,
            complete_restore_validation_seconds=time.perf_counter()-write_finished,
            full_restore_verified=True,RNG_unchanged=True,uncompressed_disk_file_created=False,
            original_device_restore_verified=original_device_restore)
        lock=__import__('contextlib').nullcontext() if self.synthetic else archive_lock(task)
        with lock:
            partial.rename(path)
            with (self.root/'SNAPSHOT_INDEX.jsonl').open('a',encoding='utf-8') as f:
                f.write(json.dumps(receipt,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
        self.count+=1;return path


def install_native_collector(video,collector,a5_fields,valid_fields):
    """Read-only input observer around the installed native module for A0 only."""
    import torch
    from uniform_control import gather_source_strength,source_slots_gpu
    from observer_fields import cpu_shadow_fields
    cache=torch.as_tensor(np.stack([a5_fields[i][video.slice_h,video.slice_w] for i in range(64)]),dtype=torch.float32,device=video.device)
    valid=torch.as_tensor(np.stack([valid_fields[i][video.slice_h,video.slice_w] for i in range(64)]),dtype=torch.bool,device=video.device)
    namespace=video.ba.__func__.__globals__;original=namespace['droid_backends']
    class Observer:
        def __getattr__(self,name):return getattr(original,name)
        def ba(self,*args):
            phase=getattr(video,'_task011b_phase',None)
            if eligible(phase,args,video.metric_depth_reg):
                a7,proof=gather_source_strength(video,args,cache,valid)
                slots=source_slots_gpu(args[11],args[13],args[14],int(video.counter.value))
                keys=video.timestamp.index_select(0,slots).long()
                nv=valid.index_select(0,keys);mono=args[3].index_select(0,slots)
                r5=torch.where(nv&(mono>0),cache.index_select(0,keys),0.)
                # Observer-only shadow fields never enter original.ba. Copy
                # native selected values once and create inactive zero slots in
                # immutable CPU storage. Keep all30 original BA args untouched.
                a5_host,a7_host,vf_host=cpu_shadow_fields(tuple(video.disps.shape),
                    slots.detach().cpu(),r5.detach().cpu(),
                    a7.index_select(0,slots).detach().cpu(),nv.detach().cpu())
                proof=dict(proof,observer_auxiliary_storage='CPU_SOURCE_COPY_ZERO_INACTIVE_V1',
                    native_30_argument_devices_unchanged=True)
                collector.capture(phase,args,True,a5_host,a7_host,vf_host,proof)
            return original.ba(*args)
    namespace['droid_backends']=Observer()
    return dict(A0_native_math_unchanged=True,all_eligible_calls_observed=True,reference='A0 installed original')
