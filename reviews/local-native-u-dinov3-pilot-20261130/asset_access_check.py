"""Check existing official download access without requesting new access."""
import json,pathlib,concurrent.futures,time,requests
from huggingface_hub import get_token
ROOT=pathlib.Path(__file__).resolve().parent
def check(row):
    name,url,headers=row;start=time.perf_counter();out=dict(name=name)
    try:
        r=requests.get(url,headers=headers,timeout=(10,20),stream=True,allow_redirects=False)
        out.update(status=r.status_code,error_code=r.headers.get('X-Error-Code'),bytes=r.headers.get('content-length'))
        if name=='github_commit' and r.status_code==200:out['commit']=r.json()['sha']
        elif name=='github_raw_hub' and r.status_code==200:
            (ROOT/'results/OFFICIAL_HUB_UTILS.py.txt').write_text(r.text,encoding='utf-8')
        r.close()
    except Exception as e:out['error_type']=type(e).__name__
    out['seconds']=time.perf_counter()-start;return out
token=get_token();headers={'Authorization':'Bearer '+token} if token else {}
jobs=[('hf_existing_access','https://huggingface.co/facebook/dinov3-vits16-pretrain-lvd1689m/resolve/114c1379950215c8b35dfcd4e90a5c251dde0d32/model.safetensors',headers),
      ('github_commit','https://api.github.com/repos/facebookresearch/dinov3/commits/main',{}),
      ('github_raw_hub','https://raw.githubusercontent.com/facebookresearch/dinov3/main/dinov3/hub/utils.py',{})]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(check,jobs))
(ROOT/'results/ASSET_ACCESS_CHECK.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
print(json.dumps(rows,indent=2))
