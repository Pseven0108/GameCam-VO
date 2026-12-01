import csv,json,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent;P=HERE/'part1'
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def main():
 final=rows(P/'score_v2/FINAL64_METRICS.csv');online=rows(P/'score_v2/ONLINE_KEYFRAME_METRICS.csv')
 names=['RAW','CAUSAL_RAW_MEDIAN','CAUSAL_DAMPED_GATED_INIT_MAD','CAUSAL_CLEAN_LATEST_MEDIAN','OFFLINE_GLOBAL_SCALE']
 fig,ax=plt.subplots(2,4,figsize=(17,7),sharex=True)
 for j,w in enumerate(json.loads((Path(r'D:\aaa\GameCam-VO-CAUSAL-D0-PROBE-20261201-RECOVERY-003')/'PROTOCOL.json').read_text())['windows']):
  for i,arm in enumerate(('D1','D0')):
   a=ax[i,j]
   for method in names[1:-1]:
    data=rows(P/'outputs'/w['window']/f'{arm}_{method}_input_scale.csv');a.plot([int(r['input_timestamp']) for r in data],[float(r['scale']) for r in data],label=method.replace('CAUSAL_',''))
   a.set_title(w['environment']+' / '+arm);a.grid(alpha=.25);a.set_xlabel('Input index');a.set_ylabel('Output scale multiplier')
 ax[0,0].legend(fontsize=7);fig.tight_layout();fig.savefig(P/'CLEAN_LATEST_SCALE_CURVES.png',dpi=150);plt.close(fig)
 text=['# Clean-latest CPU replay — four VIPER development windows','',
 'All predictions were sealed before the independent score_v2 GT scorer read GT. No new GPU run, model inference, BA write or parameter tuning was performed in Part 1. The source RECOVERY-003 outputs and score_v2 are preserved.','',
 'The first main-loop observation is skipped. Only supported windows with between-frame log MAD <= 0.11486409730327682 update the timestamp-keyed latest-value history. All 64-frame history is retained; there is no per-step 5% ramp limit.','',
 '## D0 online keyframe results','',
 '| Environment | Method | SE3 ATE | Path ratio |','|---|---|---:|---:|']
 for r in online:
  if r['arm']=='D0' and r['method'] in names:text.append(f"| {r['environment']} | {r['method']} | {float(r['ate_se3_rmse']):.5f} | {float(r['raw_path_ratio']):.5f} |")
 text+=['','## Interpretation','',
 'Clean-latest improves the D0 online-keyframe ATE in all four development windows compared with the original damped/MAD-gated filter. Day terminal-scale overshoot is reduced; Rain no longer remains locked near 1.134. Night still has substantial under-scale/shape error. This is diagnostic evidence on the same development windows, not an independent test or a universal success claim.','',
 'For the final 64-frame trajectory, using the terminal causal scale as a single uniform multiplier is an offline post-processing diagnostic. It does not reconstruct the online stream. The online stream instead scales newly emitted translation increments, has possible initialization latency, and can change exported online trajectory shape even though native BA states and rotations remain unchanged.','',
 'VIPER translations use game-coordinate units. UniDepth/VO agreement does not independently establish metre accuracy.','',
 'The optional damped variant was not added; the requested median rule was evaluated without post-GT tuning.']
 (P/'FINAL_REVIEW.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
 print(json.dumps(dict(status='PART1_REPORTED',figure=str(P/'CLEAN_LATEST_SCALE_CURVES.png'))))
if __name__=='__main__':main()
