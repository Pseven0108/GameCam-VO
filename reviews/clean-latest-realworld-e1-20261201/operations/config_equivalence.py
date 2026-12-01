"""Compare each completed E1 config with its sealed Native counterpart."""
import json
from pathlib import Path
import yaml,numpy as np
from input_adapter import HERE,OLD,NATIVE,sha,processed,K_out

ALLOWED={'inherit_from','data.input_folder','data.output','run_arm'}

def flatten(value,prefix=''):
 result={}
 for key,item in value.items():
  name=prefix+'.'+str(key) if prefix else str(key)
  if isinstance(item,dict):result.update(flatten(item,name))
  else:result[name]=item
 return result

def main():
 if not (HERE/'E1_SERIAL_COMPLETE.json').exists():raise RuntimeError('Four completed E1 runs required')
 rows=[];image_rows=[]
 for sequence,old_attempt in NATIVE.items():
  old=OLD/'received'/old_attempt;new=HERE/'received'/f'e1_{sequence}_b560_s43_a01'
  configs=[yaml.safe_load((p/'config.yaml').read_text()) for p in (old,new)]
  a,b=map(flatten,configs)
  differences=[dict(key=k,native=a.get(k),E1=b.get(k),allowed=k in ALLOWED) for k in sorted(set(a)|set(b)) if a.get(k)!=b.get(k)]
  if any(not r['allowed'] for r in differences):raise RuntimeError('Unexpected algorithm config difference '+sequence+': '+json.dumps(differences))
  records=[json.loads((p/'attempt.json').read_text()) for p in (old,new)]
  ar,br=[flatten(r['resolved_config']) for r in records]
  resolved=[dict(key=k,native=ar.get(k),E1=br.get(k)) for k in sorted(set(ar)|set(br)) if ar.get(k)!=br.get(k)]
  if any(r['key'] not in ('input_folder','output') for r in resolved):raise RuntimeError('Resolved config mismatch '+sequence)
  for r in records:
   if r['source_commit']!='43c1425b7ea02633f87d70ed0d5fdf420b89a59e' or r['seed']!=43 or r['buffer']!=560:raise RuntimeError('Frozen runtime identity mismatch')
  video=next((new/'outputs').glob('*/video.npz'))
  with np.load(video,allow_pickle=False) as z:
   stamps=z['timestamps'].astype(int);images=z['images'];intrinsic=z['intrinsics']
   if not np.all(intrinsic==K_out(sequence)[None]/8):raise RuntimeError('E1 actual K differs')
   for i,stamp in enumerate(stamps):
    actual=processed(sequence,int(stamp)).transpose(2,0,1).astype(np.float32)/255.
    if not np.array_equal(actual,images[i]):raise RuntimeError('E1 actual RGB preprocessing differs '+sequence+' '+str(stamp))
  input_calls=[json.loads(line) for line in (new/'observer/INPUT_K.jsonl').read_text().splitlines()]
  if len(input_calls)!=records[1]['expected_input_frames'] or any(not np.array_equal(np.asarray(r['K_out'],np.float32),K_out(sequence)) for r in input_calls):raise RuntimeError('Per-frame actual tracker K mismatch')
  image_rows.append(dict(sequence=sequence,retained_images_bitwise_equal=len(stamps),K_low_exact=True,all_input_K_calls_exact=len(input_calls),video_sha256=sha(video)))
  rows.append(dict(sequence=sequence,status='ALGORITHM_CONFIGS_IDENTICAL',native_config_sha256=sha(old/'config.yaml'),E1_config_sha256=sha(new/'config.yaml'),allowed_path_label_differences=differences,resolved_path_differences=resolved,runtime_D_intervention='Audited separately per BA call; not a production YAML change'))
 result=dict(status='FOUR_NATIVE_E1_CONFIG_PAIRS_PASS',sequences=rows,E1_pixel_and_K_verification=image_rows,allowed_differences=sorted(ALLOWED),inherited_configs='Frozen source/config identities checked by FINAL_ASSET_INTEGRITY.json',GT_used=False)
 (HERE/'CONFIG_EQUIVALENCE_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(dict(status=result['status'],pairs=len(rows))))

if __name__=='__main__':main()
