"""Publish the already verified packet via the server's scoped GitHub REST CLI."""
import base64
import concurrent.futures
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time


def main():
    meta=json.loads(pathlib.Path(sys.argv[1]).read_text())
    root=pathlib.Path(meta['stage'])
    owner=json.loads((root/'OWNER.json').read_text())
    assert owner['bundle_sha256']==meta['bundle_sha256'] and owner['packet_commit']==meta['packet_commit']
    repo='Pseven0108/GameCam-VO';prefix='repos/'+repo+'/'
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GIT_NO_LAZY_FETCH='1')
    progress=root/'REST_PROGRESS.json'
    def record(**kw):
        progress.write_text(json.dumps(dict(time=time.time(),**kw),indent=2))
    def api(method,endpoint,body=None,allow_missing=False):
        assert endpoint==prefix.rstrip('/') or endpoint.startswith(prefix)
        payload=None
        if body is not None:
            payload=root/('api-'+hashlib.sha256(endpoint.encode()+json.dumps(body,sort_keys=True).encode()).hexdigest()+'.json')
            payload.write_text(json.dumps(body,ensure_ascii=False),encoding='utf-8')
        command=['/usr/local/bin/gamecam-gh','api','--method',method,endpoint]
        if payload:command+=['--input',str(payload)]
        try:
            for attempt in range(3):
                try:p=subprocess.run(command,capture_output=True,text=True,timeout=90,env=env)
                except subprocess.TimeoutExpired:
                    if attempt==2:raise
                    continue
                if p.returncode==0:return json.loads(p.stdout)
                if allow_missing and '404' in p.stderr:return None
                if attempt==2:
                    try:message=json.loads(p.stdout).get('message','request failed')
                    except (ValueError,AttributeError):message='request failed'
                    raise RuntimeError(method+' '+endpoint+': '+message)
                time.sleep(2**attempt)
        finally:
            if payload and payload.exists():payload.unlink()
    original=api('GET',prefix.rstrip('/'))
    assert original['id']==1450634998 and not original['private']
    parent=api('GET',prefix+'git/commits/'+meta['expected_parent'])
    assert parent['sha']==meta['expected_parent']
    branch_endpoint=prefix+'git/ref/heads/'+meta['branch']
    existing=api('GET',branch_endpoint,allow_missing=True)
    git=['git','--git-dir',str(root/'git')]
    listing=subprocess.check_output(git+['ls-tree','-r',meta['packet_commit']],env=env,text=True)
    actual={}
    for row in listing.splitlines():
        fields,path=row.split('\t',1);mode,kind,sha=fields.split()
        assert mode=='100644' and kind=='blob'
        slug=meta['slug']
        assert slug in ('stage-b1e-consensus-gauge-20261204','stage-b2-standard-robustness-20261204')
        assert path.startswith(('reviews/'+slug+'/','review-packages/'+slug+'/'))
        actual[path]=sha
    expected={row['path']:row for row in meta['files']}
    assert set(actual)==set(expected) and len(actual)==len(expected)
    binary={};elements=[]
    for path,sha in actual.items():
        row=expected[path];assert sha==row['git_sha']
        payload=subprocess.check_output(git+['cat-file','blob',sha],env=env)
        assert len(payload)==row['bytes'] and hashlib.sha256(payload).hexdigest()==row['sha256']
        if pathlib.PurePosixPath(path).suffix.lower() in ('.png','.pdf','.zip') or len(payload)>=256*1024:
            binary[sha]=payload
            elements.append(dict(path=path,mode='100644',type='blob',sha=sha))
        else:
            elements.append(dict(path=path,mode='100644',type='blob',content=payload.decode('utf-8')))
    previous=json.loads(progress.read_text()) if progress.exists() else {}
    cache=root/'UPLOADED_BLOBS.json'
    uploaded=set(json.loads(cache.read_text()).get('hashes',[])) if cache.exists() else set()
    if previous.get('status')=='CREATING_TREE' and previous.get('uploaded')==len(binary):
        # The previous attempt verified every content-addressed upload before
        # GitHub rejected its oversized tree request. Reuse those exact blobs.
        uploaded.update(binary)
    uploaded &= set(binary)
    record(status='UPLOADING_BINARY_OBJECTS',unique_binary_objects=len(binary),uploaded=len(uploaded))
    def upload(item):
        sha,payload=item
        result=api('POST',prefix+'git/blobs',dict(content=base64.b64encode(payload).decode('ascii'),encoding='base64'))
        assert result['sha']==sha
        return sha
    done=len(uploaded)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for future in concurrent.futures.as_completed([pool.submit(upload,item) for item in binary.items() if item[0] not in uploaded]):
            uploaded.add(future.result());done+=1
            cache.write_text(json.dumps(dict(hashes=sorted(uploaded))))
            record(status='UPLOADING_BINARY_OBJECTS',unique_binary_objects=len(binary),uploaded=done)
    cache.write_text(json.dumps(dict(hashes=sorted(uploaded))))
    record(status='CREATING_TREE',uploaded=done)
    # Keep each request below 512 KiB and 128 entries. Every partial tree is
    # based on the preceding one; only the final complete tree gets a commit.
    batches=[];batch=[];size=0
    for element in elements:
        n=len(json.dumps(element,ensure_ascii=False).encode('utf-8'))
        assert n<512*1024,'Large content must use a blob object'
        if batch and (len(batch)>=128 or size+n>512*1024):
            batches.append(batch);batch=[];size=0
        batch.append(element);size+=n
    if batch:batches.append(batch)
    base_tree=parent['tree']['sha']
    complete=0
    if previous.get('status')=='CREATING_TREE_BATCHES':
        assert previous['batches_total']==len(batches) and previous['uploaded']==done
        complete=int(previous['batches_complete'])
        assert 0<complete<=len(batches)
        base_tree=previous['tree']
        assert api('GET',prefix+'git/trees/'+base_tree)['sha']==base_tree
    tree={'sha':base_tree}
    for i,batch in enumerate(batches[complete:],complete+1):
        tree=api('POST',prefix+'git/trees',dict(base_tree=base_tree,tree=batch))
        base_tree=tree['sha']
        record(status='CREATING_TREE_BATCHES',uploaded=done,batches_complete=i,batches_total=len(batches),tree=base_tree)
    record(status='CREATING_COMMIT',tree=tree['sha'])
    if existing:
        commit=api('GET',prefix+'git/commits/'+existing['object']['sha'])
        assert commit['tree']['sha']==tree['sha']
        assert [x['sha'] for x in commit['parents']]==[meta['expected_parent']]
    else:
        commit=api('POST',prefix+'git/commits',dict(
            message='Seal '+meta['slug']+' review',
            tree=tree['sha'],parents=[meta['expected_parent']]))
        api('POST',prefix+'git/refs',dict(ref='refs/heads/'+meta['branch'],sha=commit['sha']))
    head=api('GET',branch_endpoint)
    assert head['object']['sha']==commit['sha']
    current=api('GET',prefix.rstrip('/'))
    assert not current['private'] and current['default_branch']==original['default_branch']
    result=dict(status='PUBLICATION_PUSHED',commit=commit['sha'],tree=tree['sha'],
        parent=meta['expected_parent'],changed_files=len(actual),credential_exported=False,
        force_push=False,visibility_changed=False,default_branch_changed=False,
        publication_transport='scoped GitHub REST API',binary_blob_hashes_verified=done)
    (root/'PUSH_RECEIPT.json').write_text(json.dumps(result,indent=2))
    record(**result)
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
