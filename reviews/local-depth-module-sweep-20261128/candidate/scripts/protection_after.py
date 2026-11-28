"""Final content/size comparison of all shared protected files; no repairs/deletions."""
import pathlib,hashlib,json
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()
def main():
    original=json.loads((TASK/'reports/PROTECTION_BEFORE.json').read_text());rows=[]
    for e in original['files']:
        p=pathlib.Path(e['path']);exists=p.exists();size=p.stat().st_size if exists else None;digest=sha(p) if exists else None
        rows.append(dict(path=str(p),exists=exists,bytes=size,sha256=digest,passed=exists and size==e['bytes'] and digest==e['sha256']))
    out=TASK/'reports/PROTECTION_AFTER.json'
    out.open('x').write(json.dumps(dict(total=len(rows),passed=sum(e['passed'] for e in rows),all_unchanged=all(e['passed'] for e in rows),files=rows),indent=2)+'\n')
    print('PROTECTED_FILES',sum(e['passed'] for e in rows),'/',len(rows))
    if not all(e['passed'] for e in rows):raise RuntimeError('Protected asset changed; do not report preservation')
if __name__=='__main__':main()
