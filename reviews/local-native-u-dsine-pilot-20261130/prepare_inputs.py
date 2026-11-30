"""Freeze approved inputs and official model identity without GT deserialization."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
from dsine_utils import *
import numpy as np
assert not (ROOT/'INPUT_LOCK.json').exists()
files={ROOT/f for f in ['PROTOCOL.json','AUTHORIZATION.json','assets/dsine_exp001_cvpr2024.pt','assets/geffnet-1.0.2-py3-none-any.whl','results/DSINE_SOURCE.json']}
source=path(SOURCE_WIN)
for folder in [source,ROOT/'reference/DSINE',ROOT/'toolchain/deps/geffnet']:
    files.update(f for f in folder.rglob('*') if f.is_file() and '.git' not in f.parts and '__pycache__' not in f.parts and f.suffix in {'.py','.cu','.cpp','.h','.yaml','.txt','.md'})
for f in ['D:/aaa/GameCam-VO/data/sota_assets/DROID_W/weights/droid.pth','D:/aaa/GameCam-VO-TASK011B/experiments/TASK011B/configs/frozen_r2.yaml','D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/offline_eval.py','D:/aaa/GameCam-VO-TASK011E-R4/experiments/TASK011E_R4/frozen_metrics/fullseq_common.py']:
    files.add(path(f))
rows=[]
for w in plan()['windows']:
    data,cache=path(w['data']),path(w['cache']);m=read(data/'INPUT_MANIFEST.json')
    assert [r['rgb_id'] for r in m['frames']]==list(range(w['rgb_start'],w['rgb_start']+64))
    files.update([data/'INPUT_MANIFEST.json',data/'offline_gt.npz'])
    for r in m['frames']:
        f=data/'rgb'/r['filename'];assert sha(f)==r['sha256'];files.add(f)
    for kind in ['features','depth']:
        receipt=cache/f'{kind}_RECEIPT_064.json';files.add(receipt);rr=read(receipt)['records']
        assert len(rr)==64 and [r['index'] for r in rr]==list(range(64))
        for r in rr:
            f=cache/kind/f'{r["index"]:05d}.npz';assert sha(f)==r['sha256'];files.add(f)
            with np.load(f,allow_pickle=False) as z:
                a=z['feature'] if kind=='features' else z['native_depth']
                assert a.shape==((25,45,384) if kind=='features' else (360,640)) and a.dtype==np.float32 and np.isfinite(a).all()
    rows.append(dict(window=w['window'],rgb=64,depth=64,features=64,GT_deserialized=False))
write(ROOT/'INPUT_LOCK.json',dict(status='FROZEN_BEFORE_GPU',files=[dict(path=str(f.resolve()),bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(files,key=str)],windows=rows,original_extension_expected_sha256=EXT_SHA,protocol_sha256=sha(ROOT/'PROTOCOL.json')))
print('INPUTS_FROZEN',len(files),flush=True)
