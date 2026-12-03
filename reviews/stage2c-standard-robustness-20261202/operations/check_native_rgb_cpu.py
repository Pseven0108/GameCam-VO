"""Compare admitted RGB preprocessing against the actual frozen native method."""
import ast
import hashlib
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
import torch
from control import HERE,write
from prepare_inputs import processed_bgr,ARCHIVE

assert not torch.cuda.is_initialized()
torch.set_num_threads(2);cv2.setNumThreads(2)
path=HERE/'source_reference/src/utils/datasets.py'
tree=ast.parse(path.read_text(encoding='utf-8'))
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BaseDataset')
fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='get_color')
results=[]
with zipfile.ZipFile(ARCHIVE) as archive:
    for meta in json.loads((HERE/'NEW_SEQUENCE_METADATA.json').read_text())['sequences']:
        c=meta['config']['cam'];cam=SimpleNamespace(**c)
        cam.color_paths=['native_CPU_sample.jpg']
        cam.distortion=np.asarray(c['distortion']) if c.get('distortion') is not None else None
        cam.W_out_with_edge=c['W_out']+2*c['W_edge'];cam.H_out_with_edge=c['H_out']+2*c['H_edge']
        for f in ('fx','fy','cx','cy'):setattr(cam,f+'_orig',c[f])
        for index in (0,meta['frames']-1):
            source=meta['sources'][index]
            blob=archive.read(source['member']) if 'member' in source else Path(source['path']).read_bytes()
            raw=cv2.imdecode(np.frombuffer(blob,np.uint8),cv2.IMREAD_COLOR)
            adapter=processed_bgr(blob,c)
            cv=SimpleNamespace(imread=lambda _:raw.copy(),resize=cv2.resize,undistort=cv2.undistort)
            ns=dict(cv2=cv,torch=torch,np=np)
            exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(path),'exec'),ns)
            actual=ns['get_color'](cam,0)
            expected=torch.from_numpy(adapter).float().permute(2,0,1)[[2,1,0]][None]/255.
            assert torch.equal(actual,expected),(meta['sequence'],index)
            results.append(dict(sequence=meta['sequence'],index=index,exact_native_pixel_match=True,
                source_rgb_sha256=hashlib.sha256(blob).hexdigest(),
                processed_rgb_sha256=hashlib.sha256(adapter[:,:,::-1].copy().tobytes()).hexdigest()))
assert len(results)==16 and not torch.cuda.is_initialized()
write(HERE/'NATIVE_RGB_PREPROCESSING_CHECKS.json',dict(status='PASS',samples=results,count=len(results),
    CUDA_initialized=False,GT_access=False,source='AST-extracted frozen BaseDataset.get_color; exact float32 tensor comparison'))
print('NATIVE_RGB_PREPROCESSING_EQUIVALENCE_PASS',len(results),flush=True)
