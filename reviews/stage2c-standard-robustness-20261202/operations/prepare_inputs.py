"""Freeze RGB-only inputs, using native image transforms and historical RGB lists."""
import argparse
import copy
import csv
import hashlib
import io
import json
import shutil
import sys
import tarfile
import time
import zipfile
from pathlib import Path
import cv2
import numpy as np
import yaml
from control import HERE,write,remote,transfer
from protocol import CANARY,NEW,LONG,LOCAL_MIN_FREE,DATA,DATA_MIN_FREE

ROOT=HERE.parent.parent
OLD=HERE.parent/'STAGE2A_BA_PRIOR_CANARY_20261202'
REAL=HERE.parent/'REALWORLD_7SEQ_SERVER_20261201'
UP=ROOT/'baselines/droid_w/upstream'
ARCHIVE=ROOT/'datasets/DROID-W/archives/DROID-W.zip'
NAMES={'bonn_balloon':'rgbd_bonn_balloon','sitting_static':'rgbd_dataset_freiburg3_sitting_static',
       'walking_halfsphere':'rgbd_dataset_freiburg3_walking_halfsphere'}
COUNTS=dict(downtown2=2200,downtown4=1794,downtown5=2157,downtown6=1900,downtown7=1900,
            bonn_balloon=439,sitting_static=705,walking_halfsphere=1065)

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
    return h.hexdigest()

def load_cfg(path):
    d=yaml.safe_load(path.read_text(encoding='utf-8'))
    inherited=d.get('inherit_from')
    if inherited and inherited.startswith('/root/'):
        # Saved cfg.yaml is the fully resolved runtime configuration. Its
        # informational inheritance path belongs to the historical server.
        assert all(k in d for k in ('cam','tracking','mapping','mono_prior','traj_filler'))
        inherited=None
    base=load_cfg(UP/inherited) if inherited else {}
    def merge(a,b):
        for k,v in b.items():
            if isinstance(v,dict):merge(a.setdefault(k,{}),v)
            else:a[k]=v
    merge(base,d);base.pop('inherit_from',None);return base

def K_out(c):
    k=np.asarray([c[n] for n in ('fx','fy','cx','cy')],np.float32)
    h,w=c['H_out']+2*c['H_edge'],c['W_out']+2*c['W_edge']
    k[0]*=w/c['W'];k[1]*=h/c['H'];k[2]*=w/c['W'];k[3]*=h/c['H']
    k[2]-=c['W_edge'];k[3]-=c['H_edge'];return k.tolist()

def processed_bgr(blob,c):
    im=cv2.imdecode(np.frombuffer(blob,np.uint8),cv2.IMREAD_COLOR)
    assert im is not None and list(im.shape[:2])==[c['H'],c['W']]
    if c.get('distortion') is not None:
        K=np.array([[c['fx'],0,c['cx']],[0,c['fy'],c['cy']],[0,0,1.]],np.float64)
        im=cv2.undistort(im,K,np.asarray(c['distortion']))
    im=cv2.resize(im,(c['W_out']+2*c['W_edge'],c['H_out']+2*c['H_edge']))
    y,x=c['H_edge'],c['W_edge']
    return im[y:y+c['H_out'],x:x+c['W_out']].copy()

def admit():
    assert not (HERE/'DATA_ADMISSION.json').exists()
    transfer=json.loads((REAL/'LOCAL_DATA_TRANSFER_MANIFEST.json').read_text())
    rows=[];configs={}
    with zipfile.ZipFile(ARCHIVE) as archive:
        members=archive.namelist()
        for seq in NEW:
            if seq in LONG:
                cfg_path=UP/f'configs/Dynamic/DROIDW/{seq}.yaml'
                cfg=load_cfg(cfg_path)
                paths=sorted(x for x in members if f'/{seq}/images_anonymized/' in '/'+x and x.endswith('.jpg'))
                sources=[dict(archive=str(ARCHIVE),member=x) for x in paths]
                configs[cfg_path.relative_to(UP).as_posix()]=sha(cfg_path)
                provenance=dict(type='ZIP_RGB_members_sorted',archive=str(ARCHIVE),config=str(cfg_path))
            else:
                name=f'native_{seq}_b560_server_a01'
                cfg_path=REAL/'received'/name/'outputs'/NAMES[seq]/'cfg.yaml'
                cfg=load_cfg(cfg_path)
                rgb_index={x['relative_path']:Path(x['local_path']) for x in transfer[seq]}
                association=REAL/'evaluation'/name/'RGB_GT_ASSOCIATION.csv'
                # This CSV contains image/time indices, never pose coordinates.
                # Only rgb_file is selected; no GT file or trajectory is opened.
                with association.open(encoding='utf-8-sig',newline='') as f:
                    chosen=[r['rgb_file'] for r in csv.DictReader(f)]
                sources=[dict(path=str(rgb_index[r]),rgb_file=r) for r in chosen]
                assert all(Path(s['path']).is_file() for s in sources)
                provenance=dict(type='historically_frozen_RGB_order_only',association_sha256=sha(association),
                    original_config=str(cfg_path),original_config_sha256=sha(cfg_path))
            assert len(sources)==COUNTS[seq],(seq,len(sources))
            cfg['tracking']['buffer']=900 if seq in LONG else 560
            assert cfg['tracking']['uncertainty_params']['gamma_depth']==(.01 if seq in LONG else .001)
            c=cfg['cam']
            rows.append(dict(sequence=seq,domain='real',frames=len(sources),hw=[c['H_out'],c['W_out']],
                K_out=K_out(c),config=cfg,sources=sources,source_provenance=provenance))
    code=f'''import pathlib,hashlib,json
root=pathlib.Path('/root/rivermind-data/REALWORLD_7SEQ_SERVER_20261201T122912/source')
files={configs!r};actual={{r:hashlib.sha256((root/r).read_bytes()).hexdigest() for r in files}}
assert actual==files,(files,actual)
print(json.dumps(dict(status='PASS',native_configs=actual)))
'''
    verified=json.loads(remote(code))
    write(HERE/'NEW_SEQUENCE_METADATA.json',dict(sequences=rows,GT_pose_read=False))
    write(HERE/'DATA_ADMISSION.json',dict(status='RGB_METADATA_ADMITTED_CPU_ONLY',
        canary_sequences=list(CANARY),new_sequences=[{k:r[k] for k in ('sequence','frames','hw','K_out','source_provenance')} for r in rows],
        native_configs_verified=verified,local_free_bytes=shutil.disk_usage(HERE).free,
        local_GPU_admission_required_bytes=LOCAL_MIN_FREE,GPU_admitted=False,GT_pose_read=False,
        candidate_selected_on_new_sequences=False,time=time.time()))
    print('DATA_ADMISSION_PASS',len(rows),'new_sequences',sum(r['frames'] for r in rows),'frames',flush=True)

def stream_remote_package(package,metadata):
    """Delete only a newly generated local cache after complete remote proof."""
    p=Path(package['path']);seq=package['sequence']
    target=DATA+'/input_packages/'+p.name
    code=f'''import pathlib,json,shutil
root=pathlib.Path({DATA!r});owner=dict(task='STAGE2C_STANDARD_ROBUSTNESS_20261202',policy='KEEP_REMOTE_ONLINE')
if root.exists():assert json.loads((root/'OWNER.json').read_text())==owner
else:root.mkdir();(root/'OWNER.json').write_text(json.dumps(owner))
for folder in [root/'input_packages',root/'input_metadata']:folder.mkdir(exist_ok=True)
target=pathlib.Path({target!r})
assert shutil.disk_usage(root).free>({0 if package.get('remote_verified_sha256') else package['bytes']})+{DATA_MIN_FREE}
print(json.dumps(dict(exists=target.exists())))
'''
    exists=json.loads(remote(code))['exists']
    receipt=HERE/'input_receipts'/f'{seq}.json'
    if not exists:
        assert p.stat().st_size==package['bytes'] and sha(p)==package['sha256']
        transfer(p,target+'.uploading')
    transfer(receipt,DATA+'/input_metadata/'+f'{seq}.json')
    code=f'''import pathlib,json,hashlib,tarfile,time
root=pathlib.Path({DATA!r});target=pathlib.Path({target!r});upload=pathlib.Path({(target+'.uploading')!r})
if not target.exists():
 assert upload.stat().st_size=={package['bytes']} and hashlib.sha256(upload.read_bytes()).hexdigest()=={package['sha256']!r}
 upload.rename(target)
assert target.stat().st_size=={package['bytes']} and hashlib.sha256(target.read_bytes()).hexdigest()=={package['sha256']!r}
meta=json.loads((root/'input_metadata'/{(seq+'.json')!r}).read_text())['metadata']
expected={{'inputs/'+meta['sequence']+'/'+r['file']:r for r in meta['images']}}
with tarfile.open(target) as archive:
 members=archive.getmembers();assert len(members)==len(expected)
 for member in members:
  assert member.isfile() and member.name in expected
  row=expected[member.name];assert member.size==row['bytes']
  assert hashlib.sha256(archive.extractfile(member).read()).hexdigest()==row['png_sha256']
print(json.dumps(dict(sequence={seq!r},remote_path=str(target),remote_verified_sha256={package['sha256']!r},verified_frames=len(expected),time=time.time())))
'''
    proof=json.loads(remote(code,timeout=300));package.update(proof)
    write(receipt,dict(metadata=metadata,package=package,remote_verification=proof))
    resolved=p.resolve();assert resolved.parent==(HERE/'packages').resolve()
    if resolved.exists():
        assert resolved.stat().st_size==package['bytes'] and sha(resolved)==package['sha256']
        resolved.unlink()
    package['local_generated_cache_removed_after_remote_verification']=True
    write(receipt,dict(metadata=metadata,package=package,remote_verification=proof))
    print('REMOTE_VERIFIED_LOCAL_CACHE_REMOVED',seq,package['bytes'],flush=True)

def freeze(stream=False):
    assert shutil.disk_usage(HERE).free>=LOCAL_MIN_FREE,'Local 40 GiB gate'
    assert not (HERE/'INPUTS_FROZEN.json').exists()
    old=json.loads((OLD/'INPUTS_FROZEN.json').read_text())
    seqs=copy.deepcopy(old['sequences']);new=json.loads((HERE/'NEW_SEQUENCE_METADATA.json').read_text())['sequences']
    packages=[]
    for row in seqs:
        p=OLD/'packages'/f"inputs_{row['sequence']}.tar"
        packages.append(dict(sequence=row['sequence'],path=str(p),bytes=p.stat().st_size,sha256=sha(p)))
    cv2.setNumThreads(2)
    with zipfile.ZipFile(ARCHIVE) as archive:
        for meta in new:
            seq=meta['sequence'];p=HERE/'packages'/f'inputs_{seq}.tar';p.parent.mkdir(exist_ok=True)
            receipt=HERE/'input_receipts'/f'{seq}.json'
            if receipt.exists():
                previous=json.loads(receipt.read_text());package=previous['package'];row=previous['metadata']
                assert row['frames']==meta['frames'] and row['config']==meta['config']
                if stream:stream_remote_package(package,row)
                else:assert p.stat().st_size==package['bytes'] and sha(p)==package['sha256']
                seqs.append(row);packages.append(package)
                print('INPUT_FREEZE_RESUMED',seq,flush=True);continue
            tmp=p.with_suffix('.partial');assert not p.exists() and not tmp.exists()
            c=meta['config']['cam'];images=[]
            with tarfile.open(tmp,'w') as out:
                for i,source in enumerate(meta['sources']):
                    b=archive.read(source['member']) if 'member' in source else Path(source['path']).read_bytes()
                    im=processed_bgr(b,c)
                    ok,png=cv2.imencode('.png',im,[cv2.IMWRITE_PNG_COMPRESSION,2]);assert ok
                    assert np.array_equal(cv2.imdecode(png,cv2.IMREAD_COLOR),im)
                    blob=png.tobytes();filename=f'rgb/{i:05d}.png'
                    tarinfo=tarfile.TarInfo(f'inputs/{seq}/{filename}');tarinfo.size=len(blob);tarinfo.mtime=0
                    out.addfile(tarinfo,io.BytesIO(blob))
                    images.append(dict(index=i,file=filename,bytes=len(blob),png_sha256=hashlib.sha256(blob).hexdigest(),
                        rgb_sha256=hashlib.sha256(im[:,:,::-1].copy().tobytes()).hexdigest(),source_rgb_sha256=hashlib.sha256(b).hexdigest(),**source))
                    if (i+1)%400==0:print('RGB_FREEZE',seq,i+1,'/',meta['frames'],flush=True)
            tmp.rename(p)
            row={k:v for k,v in meta.items() if k!='sources'}
            row.update(images=images,bytes=sum(x['bytes'] for x in images),input_order='Frozen native RGB list; no new GT associations')
            seqs.append(row);packages.append(dict(sequence=seq,path=str(p),bytes=p.stat().st_size,sha256=sha(p)))
            write(HERE/'input_receipts'/f'{seq}.json',dict(metadata=row,package=packages[-1]))
            print('RGB_FROZEN',seq,meta['frames'],p.stat().st_size,flush=True)
            if stream:stream_remote_package(packages[-1],row)
    assert len(seqs)==16
    write(HERE/'INPUT_PACKAGES.json',dict(packages=packages,GT_pose_read=False))
    write(HERE/'INPUTS_FROZEN.json',dict(status='FROZEN_PRE_GT',GT_pose_read=False,sequences=seqs,
        total_frames=sum(r['frames'] for r in seqs),bytes=sum(r['bytes'] for r in seqs),
        historical_eight_manifest_sha256=sha(OLD/'INPUTS_FROZEN.json'),time=time.time()))
    print('ALL16_INPUTS_FROZEN',len(seqs),sum(p['bytes'] for p in packages),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['admit','freeze']);p.add_argument('--stream-remote-packages',action='store_true');a=p.parse_args()
    admit() if a.action=='admit' else freeze(a.stream_remote_packages)
