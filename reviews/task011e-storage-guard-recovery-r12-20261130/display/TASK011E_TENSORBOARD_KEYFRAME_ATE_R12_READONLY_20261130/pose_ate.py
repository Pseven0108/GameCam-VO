"""Read only small pose fields from immutable, already archived A0 snapshots.

No PyTorch/model import, remote connection, native BA or full snapshot loading.
Unknown pickle globals, incomplete archives and mismatched frame IDs fail closed.
"""
import ast,collections,dataclasses,hashlib,io,json,pathlib,pickle,sys,time,zipfile
import numpy as np

BASE=pathlib.Path(__file__).resolve().parent
RECOVERY=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'
sys.path.insert(0,str(RECOVERY))
from archive_store import ArchivedFile
from stream_snapshot_io import StreamReader

@dataclasses.dataclass(frozen=True)
class Kind:
    dtype:str
    itemsize:int

@dataclasses.dataclass(frozen=True)
class Storage:
    key:str
    kind:Kind
    count:int

@dataclasses.dataclass(frozen=True)
class Tensor:
    storage:Storage
    offset:int
    shape:tuple
    stride:tuple

KINDS={name:Kind(dtype,size) for name,dtype,size in [
    ('FloatStorage','f4',4),('DoubleStorage','f8',8),('HalfStorage','f2',2),
    ('BFloat16Storage','u2',2),('LongStorage','i8',8),('IntStorage','i4',4),
    ('ShortStorage','i2',2),('ByteStorage','u1',1),('CharStorage','i1',1),('BoolStorage','?',1)]}

def rebuild(storage,offset,shape,stride,*unused):
    if not isinstance(storage,Storage):raise ValueError('Invalid Tensor storage')
    return Tensor(storage,int(offset),tuple(shape),tuple(stride))

class MetadataOnly(pickle.Unpickler):
    def find_class(self,module,name):
        if module=='torch' and name in KINDS:return KINDS[name]
        if module=='torch._utils' and name in ('_rebuild_tensor','_rebuild_tensor_v2'):return rebuild
        if (module,name)==('collections','OrderedDict'):return collections.OrderedDict
        raise pickle.UnpicklingError('Unapproved metadata global: '+module+'.'+name)
    def persistent_load(self,pid):
        if not isinstance(pid,tuple) or len(pid)!=5 or pid[0]!='storage' or not isinstance(pid[1],Kind):
            raise pickle.UnpicklingError('Unsupported storage descriptor')
        if not isinstance(pid[2],str) or not pid[2].isdigit() or not isinstance(pid[4],int) or pid[4]<0:
            raise pickle.UnpicklingError('Invalid storage identity')
        return Storage(pid[2],pid[1],pid[4])

class ReadBudget(io.RawIOBase):
    def __init__(self,source,per_read,total):
        self.source=source;self.per_read=per_read;self.limit=total;self.total=0
        position=source.tell();source.seek(0,2);self.size=source.tell();source.seek(position)
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.source.tell()
    def seek(self,*args):return self.source.seek(*args)
    def read(self,size=-1):
        if size<0:size=max(0,self.size-self.tell())
        if size>self.per_read or self.total+size>self.limit:
            raise ValueError('Selective-reader byte budget exceeded; no full-load fallback')
        raw=self.source.read(size);self.total+=len(raw);return raw
    def readinto(self,buffer):
        raw=self.read(len(buffer));buffer[:len(raw)]=raw;return len(raw)

def extract(manifest):
    started=time.perf_counter()
    info=json.loads(pathlib.Path(manifest).read_text(encoding='utf-8'))
    if info['kind']!='compressed_snapshot':raise ValueError('Not a sealed Tensor snapshot')
    with ArchivedFile(manifest) as archive:
        compressed=ReadBudget(archive,2*1024**2,8*1024**2)
        with StreamReader(compressed) as stream:
            raw=ReadBudget(stream,512*1024,2*1024**2)
            with zipfile.ZipFile(raw) as z:
                names=z.namelist();matches=[n for n in names if n.endswith('/data.pkl')]
                if len(matches)!=1:raise ValueError('Ambiguous metadata record')
                meta=matches[0];prefix=meta[:-len('data.pkl')]
                if z.getinfo(meta).file_size>256*1024:raise ValueError('Metadata exceeds bounded contract')
                record=MetadataOnly(io.BytesIO(z.read(meta))).load()
                if z.read(prefix+'byteorder')!=b'little':raise ValueError('Unexpected Tensor byte order')
                if record['synthetic'] or record['phase']!='FRONTEND_MAIN_LOOP_LOCAL_BA':raise ValueError('Wrong snapshot scope')
                pose=record['args'][0]
                if not isinstance(pose,Tensor) or pose.shape!=(500,7) or pose.stride!=(7,1) or pose.offset!=0 or pose.storage.kind!=KINDS['FloatStorage']:
                    raise ValueError('Frozen pose layout mismatch')
                name=prefix+'data/'+pose.storage.key
                n=pose.storage.count*pose.storage.kind.itemsize
                if n!=14000 or z.getinfo(name).file_size!=n:raise ValueError('Pose storage budget mismatch')
                values=np.frombuffer(z.read(name),dtype='<f4').reshape(pose.shape).copy()
                expected=record['argument_manifest'][0]
                digest=hashlib.sha256(values.tobytes()).hexdigest()
                if expected['name']!='poses' or digest!=expected['sha256']:raise ValueError('Pose numeric SHA mismatch')
                integrity=record['_storage_integrity']
                desc=next(v for v in integrity['tensors'] if v['path']=='root.args.0')
                storage=integrity['storages'][desc['alias_group']]
                if storage['sha256']!=digest or storage['bytes']!=n:raise ValueError('Pose full-storage integrity mismatch')
    stats=dict(seconds=time.perf_counter()-started,compressed_bytes_read=compressed.total,
        serialized_bytes_read=raw.total,pose_storage_bytes=n,pose_sha256=digest,
        raw_snapshot_bytes=stream.index['raw_bytes'],full_snapshot_loaded=False,Torch_imported='torch' in sys.modules)
    return record,values,stats,info

def w2c_centers(poses):
    poses=np.asarray(poses,dtype=np.float64)
    if poses.ndim!=2 or poses.shape[1]!=7 or not np.isfinite(poses).all():raise ValueError('Nonfinite or malformed poses')
    q=poses[:,3:];norm=np.linalg.norm(q,axis=1)
    if np.any(np.abs(norm-1)>1e-3):raise ValueError('Invalid quaternion norm')
    x,y,z,w=(q/norm[:,None]).T
    r=np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),
        2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),
        2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],axis=1).reshape(-1,3,3)
    return -np.einsum('nji,nj->ni',r,poses[:,:3])

def frozen_alignment(path,expected_sha):
    data=pathlib.Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected_sha:raise ValueError('Frozen scorer changed')
    tree=ast.parse(data)
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='fit_alignment')
    scope={'np':np}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),scope)
    return scope['fit_alignment']

def evaluate(record,poses,window,fit):
    rows=record['source_metadata']['frames']
    if len(rows)<3:raise ValueError('Fewer than three observed BA-source keyframes')
    slots=np.array([r['source_slot'] for r in rows]);indices=np.array([r['input_timestamp'] for r in rows])
    if slots.dtype.kind not in 'iu' or indices.dtype.kind not in 'iu':raise ValueError('Noninteger frame correspondence')
    if len(set(slots.tolist()))!=len(slots) or len(set(indices.tolist()))!=len(indices):raise ValueError('Duplicate correspondence')
    if np.any(slots<0) or np.any(slots>=500) or np.any(indices<0) or np.any(indices>=64):raise ValueError('Out-of-range correspondence')
    gtpath=pathlib.Path(window['GT_path'])
    if hashlib.sha256(gtpath.read_bytes()).hexdigest()!=window['GT_sha256']:raise ValueError('Frozen GT drift')
    with np.load(gtpath,allow_pickle=False) as data:
        ids=data['rgb_ids'];camera_ids=data['camera_ids'];truth=data['gt_c2w']
        if ids.tolist()!=window['rgb_ids'] or not np.array_equal(camera_ids,ids-1) or truth.shape!=(64,4,4):
            raise ValueError('Frozen RGB/Camera/GT identity mismatch')
    if not np.isfinite(truth).all():raise ValueError('Nonfinite GT')
    order=np.argsort(indices);slots=slots[order];indices=indices[order]
    centers=w2c_centers(poses[slots]);gt=truth[indices,:3,3]
    result=dict(call=int(record['call']),seed=int(record['seed']),sequence=record['sequence'],
        attempt_id=record['attempt_id'],arm='A0',scope='PRE_BA_SOURCE_KEYFRAME_SUBSET',
        keyframes=len(slots),source_slots=slots.tolist(),input_indices=indices.tolist(),rgb_ids=ids[indices].tolist(),
        first_rgb=int(ids[indices].min()),last_rgb=int(ids[indices].max()),
        alignment_rule='Independent rigid/Sim3 fit of each observed BA-source subset, diagnostic only',
        final_full_trajectory_metric=False,units='VIPER_GAME_UNITS_NOT_ASSERTED_METERS')
    for mode in ['sim3','se3']:
        rotation,translation,scale,rank=fit(centers,gt,mode=='sim3')
        error=scale*(centers@rotation.T)+translation-gt
        result[mode+'_ate_rmse']=float(np.sqrt(np.mean(np.sum(error*error,axis=1))))
        if mode=='sim3':result.update(scale_est_to_gt=float(scale),alignment_rank=int(rank))
    return result
