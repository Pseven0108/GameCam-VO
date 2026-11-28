"""Publish the same fixed commit through the server-scoped Git Data API."""
import base64,datetime,json,subprocess,time
import publish_recovery_review as p
from transport import atomic,remote

def person(line):
    name,rest=line.rsplit(' <',1);email,stamp,offset=rest.rsplit(' ',2)
    minutes=(int(offset[1:3])*60+int(offset[3:]))*(1 if offset[0]=='+' else -1)
    zone=datetime.timezone(datetime.timedelta(minutes=minutes))
    return dict(name=name,email=email[:-1],date=datetime.datetime.fromtimestamp(int(stamp),zone).isoformat())

def main():
    receipt=json.loads((p.DELIVERY/'PUBLICATION_RECEIPT.json').read_text())
    if receipt['status']!='COMMITTED_NOT_PUSHED':raise RuntimeError('Fallback only for unpushed fixed commit')
    raw=subprocess.check_output(['git','cat-file','-p',receipt['commit']],cwd=p.PUB).decode('utf-8')
    header,message=raw.split('\n\n',1);headers=dict(line.split(' ',1) for line in header.splitlines())
    if 'parent' in headers:raise RuntimeError('This isolated review has no parent')
    listing=subprocess.check_output(['git','ls-files','--stage','-z'],cwd=p.PUB).split(b'\0')
    entries=[];objects={}
    for row in listing:
        if not row:continue
        fields,path=row.split(b'\t',1);mode,blob,stage=fields.decode().split();path=path.decode('utf-8')
        if stage!='0':raise RuntimeError('Unmerged path')
        entries.append(dict(path=path,mode=mode,type='blob',sha=blob))
        objects.setdefault(blob,base64.b64encode((p.PUB/path).read_bytes()).decode())
    payload=dict(branch=p.BRANCH,commit=receipt['commit'],tree=receipt['tree'],entries=entries,objects=objects,
        body=dict(message=message,parents=[],author=person(headers['author']),committer=person(headers['committer'])))
    code='''import json,subprocess,sys,time
x=json.load(sys.stdin)
def api(method,path,value=None):
 args=['/usr/local/bin/gamecam-gh','api','repos/Pseven0108/GameCam-VO'+path,'--method',method]
 body=None
 if value is not None:args+=['--input','-'];body=json.dumps(value).encode()
 p=subprocess.run(args,input=body,capture_output=True,timeout=120)
 if p.returncode:raise RuntimeError('Scoped Git Data API failed at '+path)
 return json.loads(p.stdout)
meta=api('GET','')
if meta['id']!=1450634998 or meta['private']:raise RuntimeError('Public repository identity drift')
existing=api('GET','/git/matching-refs/heads/'+x['branch'])
matches=[r for r in existing if r['ref']=='refs/heads/'+x['branch']]
if matches:
 if len(matches)!=1 or matches[0]['object']['sha']!=x['commit']:raise RuntimeError('Preserve other existing branch')
else:
 for expected,content in x['objects'].items():
  blob=api('POST','/git/blobs',dict(content=content,encoding='base64'))
  if blob['sha']!=expected:raise RuntimeError('Blob identity drift')
 tree=api('POST','/git/trees',dict(tree=x['entries']))
 if tree['sha']!=x['tree']:raise RuntimeError('Tree identity drift')
 commit=api('POST','/git/commits',dict(x['body'],tree=tree['sha']))
 if commit['sha']!=x['commit']:raise RuntimeError('Commit identity drift')
 ref=api('POST','/git/refs',dict(ref='refs/heads/'+x['branch'],sha=commit['sha']))
 if ref['object']['sha']!=x['commit']:raise RuntimeError('Branch identity drift')
print(json.dumps(dict(status='PUSHED',route='SERVER_SCOPED_GIT_DATA_API',commit=x['commit'],objects=len(x['objects']),files=len(x['entries']),credential_exported=False,force_push=False,research_processes_modified=False)))
'''
    atomic(p.DELIVERY/'GIT_BUNDLE_ROUTE_FAILURE.json',dict(when_unix=time.time(),status='GIT_ROUTE_FAILED_NO_RESEARCH_INTERFERENCE',staging_preserved=True,credential_exported=False))
    print('PUBLISHING_IDENTICAL_REVIEW_VIA_SERVER_API',len(objects),'unique objects',flush=True)
    result=json.loads(remote(code,json.dumps(payload).encode(),timeout=900))
    atomic(p.DELIVERY/'SERVER_PUSH_RECEIPT.json',result)
    receipt['status']='PUSHED';atomic(p.DELIVERY/'PUBLICATION_RECEIPT.json',receipt)
    print(json.dumps(p.verify(receipt),indent=2),flush=True)

if __name__=='__main__':main()
