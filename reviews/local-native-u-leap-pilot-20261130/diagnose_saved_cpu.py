"""Read saved local outputs only; no inference, fitting or threshold tuning."""
import json
import sys
import numpy as np
from pilot_utils import ROOT, plan, write

def main():
    assert (ROOT/'results/scoring/COMPLETE.json').exists()
    rows=[]
    path=ROOT/'candidate/outputs'
    with np.load(path/'BASE_U/frontend_state.npz') as z:
        stamps=z['timestamps'].copy();base=z['U'].copy()
    for arm in plan()['order']:
        with np.load(path/arm/'frontend_state.npz') as z:
            u=z['U'];same=np.array_equal(z['timestamps'],stamps)
            delta=np.abs(u-base) if same else None
            rows.append(dict(arm=arm,same_frontend_keyframe_timestamps_as_BASE=bool(same),
                native_U_mean=float(u.mean()),native_U_median=float(np.median(u)),
                native_U_weight_attenuated_percent=float(100*(u>.8).mean()),
                native_U_difference_mean_abs_vs_BASE=float(delta.mean()) if same else None,
                native_U_difference_max_abs_vs_BASE=float(delta.max()) if same else None))
    sys.path.insert(0,str(ROOT/'candidate/src'))
    from motion_control import admit_chunk
    leap=[]
    for p in sorted((ROOT/'predictions/leap').glob('chunk_*.npz')):
        with np.load(p) as z:
            ch=admit_chunk(z,plan()['leap'])
            dyn=ch['dynamic']>=.9
            leap.append(dict(chunk=p.name,observations=int(ch['valid'].size),
                raw_dynamic_observations=int(dyn.sum()),
                reliable_observations=int(ch['valid'].sum()),
                reliable_dynamic_observations=int((ch['valid']&dyn).sum()),
                reliable_dynamic_track_count=int((ch['valid']&dyn).any(0).sum())))
    write(ROOT/'results/scoring/SAVED_STATE_DIAGNOSTICS.json',dict(status='COMPLETE',native_U=rows,LEAP_admission=leap,
        interpretation='U differences show changed saved states; they do not identify a causal feedback mechanism or calibrate true error',
        model_or_GPU_forwards=0,threshold_changes=0))
    print(json.dumps(dict(native_U=rows,LEAP_admission=leap),indent=2))

if __name__=='__main__':main()
