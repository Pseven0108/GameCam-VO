"""Package all new evidence and paired sealed controls, excluding model/data assets."""
import csv
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from common import ROOT,TASK,CROSS,sha,put

NAME='GAMECAM_LOCAL_JDSA_GRID2X2_REVIEW.zip'

def cp(src,dst):
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.git','*.jpg','*.jpeg'))

def main():
    decision=json.loads((TASK/'reports/FINAL_DECISION.json').read_text(encoding='utf-8'))
    assert decision['complete']==12 and decision['scored']==48
    if shutil.disk_usage(ROOT).free<12*1024**3:raise RuntimeError('Packaging disk safety margin')
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=False);expanded=delivery/'expanded';expanded.mkdir()
    shutil.copyfile(ROOT/'FINAL_REVIEW.md',expanded/'FINAL_REVIEW.md')
    shutil.copyfile(ROOT/'README.md',expanded/'README.md')
    for name in ['src','scripts','tests','configs','reports','outputs','evaluation']:
        cp(TASK/name,expanded/'candidate'/name)
    cp(ROOT/'upstream/DROID-W',expanded/'frozen_droid_w_source')
    cp(CROSS/'candidate/src',expanded/'sealed_5x5_candidate_source')
    scripts=expanded/'reproduction_scripts';scripts.mkdir()
    for p in ROOT.glob('*.py'):shutil.copyfile(p,scripts/p.name)
    protocol=json.loads((TASK/'configs/PROTOCOL.json').read_text(encoding='utf-8'))
    copied=[]
    for ref in protocol['references']:
        label='GRID5' if ref['arm']=='A5_HI_GRID_JDSA' else ref['arm']
        target=expanded/'sealed_controls'/ref['window']/f"{label}_seed{ref['seed']}"
        cp(Path(ref['folder']),target)
        copied.append(dict(**ref,packaged_folder=target.relative_to(expanded).as_posix()))
    put(expanded/'SEALED_CONTROLS_INDEX.json',dict(controls=copied,count=36))
    for w in protocol['windows']:
        target=expanded/'input_manifests'/w['window'];target.mkdir(parents=True)
        shutil.copyfile(Path(w['data_root'])/'INPUT_MANIFEST.json',target/'INPUT_MANIFEST.json')
        for mode in ['depth','features']:
            shutil.copyfile(Path(w['cache_root'])/f'{mode}_RECEIPT_064.json',target/f'{mode}_RECEIPT_064.json')
    (expanded/'PACKAGE_CONTENTS.md').write_text(
        '# Complete 2x2-grid review\n\nStart at FINAL_REVIEW.md. Includes every new trajectory/log/config/seed, frontend/keyframe state, auxiliary JDSA array, '
        '12-run scheduler receipt, CPU checks including initial expectation failures, independent metric/protection checks, '
        'all36 sealed paired-control outputs, and source. The old results were copied for review, never recomputed or overwritten. '
        'The evaluator is shared; only the scale-grid dimension changes. '
        'No raw RGB/GT, pretrained weights, cached depth/features, built extensions, environment binaries or credentials. '
        'The complete original ZIP retains all derived arrays; GitHub expanded files omit binary arrays to limit Git history size.\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
              re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
              re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    forbidden={'.pth','.pt','.ckpt','.safetensors','.so','.dll','.exe','.whl','.jpg','.jpeg'}
    texts={'.py','.md','.json','.jsonl','.csv','.txt','.log','.yaml','.yml','.cu','.cuh','.cpp','.h','.sh','.diff'}
    rows=[];scanned=0
    for p in sorted(expanded.rglob('*')):
        if not p.is_file():continue
        if p.suffix.lower() in forbidden:raise RuntimeError('Excluded raw/model/binary file '+str(p))
        if p.suffix.lower() in texts:
            scanned+=1
            if any(pattern.search(p.read_bytes()) for pattern in patterns):raise RuntimeError('Credential pattern in '+str(p.relative_to(expanded)))
        rows.append(dict(path=p.relative_to(expanded).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    with (expanded/'SHA256_MANIFEST.csv').open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);writer.writeheader();writer.writerows(rows)
    archive=delivery/NAME
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for p in sorted(expanded.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError('ZIP CRC failure')
        for r in rows:
            data=z.read(r['path'])
            assert len(data)==r['bytes'] and hashlib.sha256(data).hexdigest()==r['sha256']
    record=dict(archive=NAME,bytes=archive.stat().st_size,sha256=sha(archive),members=len(rows)+1,internal_sha256_pass=len(rows),
                crc_pass=True,scanned_text_files=scanned,credential_matches=0,planned=12,complete=12,reused_controls=36,scored=48,
                only_scientific_change='grid5x5_to_2x2',server_connections=0)
    put(delivery/'PACKAGE_VERIFICATION.json',record)
    (delivery/(NAME+'.sha256')).write_text(record['sha256']+'  '+NAME+'\n',encoding='ascii')
    print(json.dumps(record),flush=True)

if __name__=='__main__':main()
