"""Seal full derived evidence and verify every archived byte without raw assets."""
import csv,hashlib,io,json,pathlib,re,shutil,zipfile
ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'

def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()

def main():
    data=json.loads((TASK/'evaluation/RESULTS.json').read_text())
    if data['status']!='STOPPED_AT_FIFTH_ATTEMPT_CUDA_DRIVER_ERROR' or data['all_runs']!=4 or data['failed']!=1 or data['not_started']!=7 or data['retries']!=0:raise RuntimeError('Unexpected partial accounting')
    if not json.loads((TASK/'reports/PROTECTION_AFTER.json').read_text())['all_unchanged']:raise RuntimeError('Protection failure')
    if shutil.disk_usage(ROOT).free<12*1024**3:raise RuntimeError('Local packaging safety margin')
    delivery=ROOT/'deliveries';delivery.mkdir(exist_ok=False)
    stage=delivery/'expanded';stage.mkdir()
    for sub in ['src','scripts','tests','configs','reports','outputs','evaluation']:
        shutil.copytree(TASK/sub,stage/'candidate'/sub,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copyfile(TASK/'FINAL_REVIEW.md',stage/'candidate/FINAL_REVIEW.md')
    (stage/'FINAL_REVIEW.md').write_text((TASK/'FINAL_REVIEW.md').read_text(encoding='utf-8').replace('](evaluation/','](candidate/evaluation/'),encoding='utf-8')
    # Only frozen source, not model weights, environment or compiled artifacts.
    shutil.copytree(ROOT/'upstream/DROID-W',stage/'frozen_droid_w_source',ignore=shutil.ignore_patterns('__pycache__','*.pyc','.git','*.jpg','*.jpeg'))
    (stage/'reproduction_scripts').mkdir()
    for p in ROOT.glob('*.py'):shutil.copyfile(p,stage/'reproduction_scripts'/p.name)
    (stage/'PACKAGE_CONTENTS.md').write_text(
        '# Complete evidence for the stopped paired-repeat stage\n\n12 planned slots; 4 complete new seed43 trajectories, 1 failed seed44 attempt and 7 unstarted slots. Zero retries. '
        'The full package includes every generated trajectory, native keyframe/frontend state, all auxiliary NPZ proposals including the failed attempt, raw logs, configurations, RNG receipts, source, tests and figures. '
        'Excludes raw input RGB/GT files, model weights, compiled extensions, Python environments, credentials, prior-model caches and upstream demonstration JPEGs. '
        'The source JPEGs remain unchanged in their original location; their identities remain in the frozen input/protection records. '
        'Their identities and authorized local paths are recorded. No server connection or experiment change.\n\n'
        'Start at FINAL_REVIEW.md, candidate/configs/PROTOCOL.json, candidate/evaluation/ALL_PLANNED_RUN_STATUS.csv and COMPLETED_RUN_METRICS.csv. '
        'Historical exploratory trajectories never substitute for missing repeats. The all12 evaluator is retained as an unexecuted planned script; actual scores came from evaluate_partial.py.\n',encoding='utf-8')
    patterns=[re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})'),
        re.compile(rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----'),
        re.compile(rb'[?&](?:X-Amz-Signature|X-Goog-Signature|access_token|client_secret)=[^\s&]+',re.I)]
    forbidden={'.pth','.pt','.ckpt','.safetensors','.so','.dll','.exe','.whl','.jpg','.jpeg'}
    text={'.py','.md','.json','.jsonl','.csv','.txt','.log','.yaml','.yml','.cu','.cuh','.cpp','.h','.sh','.diff'}
    rows=[];scanned=0
    for p in sorted(stage.rglob('*')):
        if not p.is_file():continue
        if p.suffix.lower() in forbidden:raise RuntimeError('Disallowed raw/binary asset '+str(p))
        if p.suffix.lower() in text:
            scanned+=1
            if any(x.search(p.read_bytes()) for x in patterns):raise RuntimeError('Credential pattern found in '+str(p.relative_to(stage)))
        rows.append(dict(path=p.relative_to(stage).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
    manifest=stage/'SHA256_MANIFEST.csv'
    with manifest.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader();w.writerows(rows)
    archive=delivery/'GAMECAM_LOCAL_DEPTH_CANDIDATE_REPEATS_REVIEW.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(stage).as_posix())
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise RuntimeError('CRC mismatch')
        for r in rows:
            b=z.read(r['path'])
            if len(b)!=r['bytes'] or hashlib.sha256(b).hexdigest()!=r['sha256']:raise RuntimeError('Internal SHA mismatch')
        members=len(z.namelist())
    receipt=dict(archive=archive.name,bytes=archive.stat().st_size,sha256=sha(archive),members=members,
        internal_sha256_pass=len(rows),crc_pass=True,scanned_text_files=scanned,credential_matches=0,
        includes_all_successful_runs=4,includes_failed_attempts=1,planned=12,not_started=7,remote_connections=0,production_edits=0)
    (delivery/'PACKAGE_VERIFICATION.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (delivery/(archive.name+'.sha256')).write_text(receipt['sha256']+'  '+archive.name+'\n',encoding='ascii')
    print(json.dumps(receipt))

if __name__=='__main__':main()
