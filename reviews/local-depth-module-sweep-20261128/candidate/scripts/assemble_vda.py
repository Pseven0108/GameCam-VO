import pathlib,json,hashlib
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    source={v:TASK/'prior_cache'/('vda_'+v) for v in ['single','stream','flip']}
    receipts={v:json.loads((p/'RECEIPT.json').read_text()) for v,p in source.items()}
    if any(r['status']!='COMPLETE_64' or len(r['frames'])!=64 for r in receipts.values()):raise RuntimeError('Incomplete VDA inputs')
    out=TASK/'prior_cache/vda';out.mkdir(exist_ok=False);records=[]
    for i in range(64):
        values={}
        for v,p in source.items():
            file=p/f'{i:05d}.npz';row=receipts[v]['frames'][i]
            if sha(file)!=row['sha256'] or row['index']!=i or row['maximum_input_index']!=i:raise RuntimeError('Causal cache/input identity drift')
            with np.load(file,allow_pickle=False) as z:values[{'single':'single','stream':'depth','flip':'flip_depth'}[v]]=z['depth'].copy()
        dest=out/f'{i:05d}.npz';np.savez_compressed(dest,**values)
        records.append(dict(index=i,rgb_id=receipts['stream']['frames'][i]['rgb_id'],sha256=sha(dest)))
    (out/'RECEIPT.json').write_text(json.dumps(dict(status='COMPLETE_64',frames=records,model_revision=receipts['stream']['model_revision'],
        independent_causal_caches=True,no_future_frames=True,source_receipts={v:sha(p/'RECEIPT.json') for v,p in source.items()}),indent=2)+'\n')
    print('VDA_ASSEMBLED',len(records))
if __name__=='__main__':main()
