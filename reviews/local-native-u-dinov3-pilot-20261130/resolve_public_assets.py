"""Inspect public research redistribution metadata, without gated access."""
import json,pathlib,concurrent.futures,time,requests
ROOT=pathlib.Path(__file__).resolve().parent
def fetch(item):
    name,url=item;out={'name':name};start=time.perf_counter()
    try:
        r=requests.get(url,timeout=(10,20));out['status']=r.status_code
        if r.status_code==200:
            data=r.json()
            if name.startswith('hf_'):
                out.update(revision=data['sha'],gated=data.get('gated'),license=(data.get('cardData') or {}).get('license'),
                  checkpoints=[v for v in data.get('siblings',[]) if '08c60483' in v['rfilename'] or v['rfilename'] in ['model.safetensors','README.md','LICENSE.md']])
            elif name=='github_commit':out['commit']=data['sha']
            else:out['answers']=[v['data'] for v in data.get('Answer',[]) if v.get('type')==1]
        r.close()
    except Exception as e:out['error_type']=type(e).__name__
    out['seconds']=round(time.perf_counter()-start,3);return out
jobs=[('hf_nyu','https://huggingface.co/api/models/nyu-visionx/RAEv2-models?blobs=true'),
      ('hf_repa','https://huggingface.co/api/models/REPA-E/iREPA-collections?blobs=true'),
      ('hf_timm','https://huggingface.co/api/models/timm/vit_small_patch16_dinov3.lvd1689m?blobs=true'),
      ('github_commit','https://api.github.com/repos/facebookresearch/dinov3/commits/main'),
      ('github_dns','https://cloudflare-dns.com/dns-query?name=api.github.com&type=A')]
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:rows=list(pool.map(fetch,jobs))
(ROOT/'results/PUBLIC_ASSET_METADATA.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
print(json.dumps(rows,indent=2))
