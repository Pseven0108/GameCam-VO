"""List official public download metadata only; never download evaluation data."""
import pathlib,sys,json
R=pathlib.Path(__file__).resolve().parent
import gdown
items=gdown.download_folder(id='1t3LMJIIrSnCGwOEf53Cyg0lkSXd3M4Hm',output=str(R/'assets'),quiet=True,
    use_cookies=False,skip_download=True,timeout=(15,40),retries=0)
rows=[dict(id=x.id,path=x.path,local_path=x.local_path) for x in items]
(R/'results/OFFICIAL_DOWNLOAD_LIST.json').write_text(json.dumps(rows,indent=2)+'\n')
chosen=[x for x in rows if 'exp001_cvpr2024' in x['path'] and x['path'].endswith('dsine.pt')]
print(json.dumps(dict(entries=len(rows),selected=chosen),indent=2))
