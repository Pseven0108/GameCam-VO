"""Read-only official asset probes. Never log tokens or signed URLs."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json,pathlib,time,concurrent.futures,urllib.parse
import requests
ROOT=pathlib.Path(__file__).resolve().parent
ORIGIN='https://dl.fbaipublicfiles.com/dinov3/dinov3_vits16/dinov3_vits16_pretrain_lvd1689m-08c60483.pth'
def probe(name,url,method='GET',direct=False,headers=None):
    start=time.perf_counter();row=dict(name=name,method=method,direct=direct)
    session=requests.Session();session.trust_env=not direct
    try:
        response=session.request(method,url,headers=headers or {},timeout=(10,15),stream=True,allow_redirects=False)
        row.update(status=response.status_code,content_type=response.headers.get('content-type'),bytes=response.headers.get('content-length'))
        if 'dns.google' in url or 'cloudflare-dns.com' in url:
            row['answers']=[v['data'] for v in response.json().get('Answer',[]) if v.get('type')==1]
        if 'huggingface.co/api/models/' in url and response.status_code==200:
            data=response.json();row.update(gated=data.get('gated'),revision=data.get('sha'),files=[v['rfilename'] for v in data.get('siblings',[])])
        response.close()
    except Exception as exc:row['error_type']=type(exc).__name__
    row['seconds']=round(time.perf_counter()-start,3);return row
def main():
    metadata_headers={};token_available=False
    try:
        from huggingface_hub import get_token
        token=get_token();token_available=bool(token)
        if token:metadata_headers={'Authorization':'Bearer '+token}
    except ImportError:pass
    tasks=[('official_origin_proxy',ORIGIN,'HEAD',False,None),('official_origin_direct',ORIGIN,'HEAD',True,None),
      ('official_hf_metadata','https://huggingface.co/api/models/facebook/dinov3-vits16-pretrain-lvd1689m','GET',False,metadata_headers),
      ('google_dns','https://dns.google/resolve?name=dl.fbaipublicfiles.com&type=A','GET',False,None),
      ('cloudflare_dns','https://cloudflare-dns.com/dns-query?name=dl.fbaipublicfiles.com&type=A','GET',False,{'accept':'application/dns-json'})]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:rows=list(pool.map(lambda v:probe(*v),tasks))
    proxies={k:dict(host=urllib.parse.urlsplit(v).hostname,port=urllib.parse.urlsplit(v).port) for k,v in os.environ.items() if k.upper() in ['HTTPS_PROXY','HTTP_PROXY','ALL_PROXY']}
    result=dict(status='ASSET_NETWORK_PROBE_ONLY',origin=ORIGIN,probes=rows,existing_hf_token_available=token_available,proxy_endpoints=proxies,model_loaded=False,CUDA_initialized=False,remote_connections=0)
    (ROOT/'results/ASSET_NETWORK_PROBE.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
