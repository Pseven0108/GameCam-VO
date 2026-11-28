"""Download only pinned, publisher-hashed model assets into the new task tree."""
import argparse,hashlib,json,pathlib,time,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser();p.add_argument('model',choices=['unidepth','vda']);a=p.parse_args()
    specs={
      'unidepth':('lpiccinelli/unidepth-v2-vitl14','52b349b514bd8b47642f67ac78cb7b5dc5c51dd9',[
         ('config.json',3848,None),('model.safetensors',1415383604,'ba73d3de735302ccc64a50f1e557122050c4b1893e6060b28dba05d6af3e67c6')]),
      'vda':('depth-anything/Metric-Video-Depth-Anything-Small','273d090f2ce17df50c2872d82c8322c45da5b4dd',[
         ('metric_video_depth_anything_vits.pth',116444063,'3c28432b4e1f0d7bb31cad5151b6313b49457db5aa58d82e85bfb0f8b1311b33')])}
    repo,revision,files=specs[a.model];out=ROOT/'candidate/model_cache'/a.model;out.mkdir(exist_ok=True)
    log=ROOT/'candidate/reports'/f'ASSET_{a.model}.json'
    if log.exists():raise FileExistsError(log)
    rows=[];total=0
    for name,size,expected in files:
        dest=out/name
        if dest.exists():raise FileExistsError(dest)
        url=f'https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true'
        start=time.time();h=hashlib.sha256();count=0
        with urllib.request.urlopen(url,timeout=90) as r, dest.with_suffix(dest.suffix+'.partial').open('xb') as f:
            while True:
                data=r.read(8*1024**2)
                if not data:break
                count+=len(data);total+=len(data)
                if count>size or total>2*1024**3:raise RuntimeError('Download cap exceeded')
                f.write(data);h.update(data)
                if count%(128*1024**2)<len(data):print(a.model,count,size,flush=True)
        if count!=size or (expected and h.hexdigest()!=expected):raise RuntimeError('Publisher integrity mismatch')
        dest.with_suffix(dest.suffix+'.partial').rename(dest)
        rows.append(dict(file=name,bytes=count,sha256=h.hexdigest(),publisher_sha256=expected,seconds=time.time()-start))
    log.write_text(json.dumps(dict(repository=repo,revision=revision,files=rows),indent=2)+'\n')
    print(json.dumps(rows),flush=True)
if __name__=='__main__':main()
