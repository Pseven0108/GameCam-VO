"""CPU views of sealed scoring outputs; no estimation or parameter fitting feedback."""
import json,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from input_adapter import HERE,OLD,NATIVE
sys.path.insert(0,str(HERE.parent.parent))
from gamecam_vo.evaluation import fit_alignment

def load(p):
 with np.load(p,allow_pickle=False) as z:return {k:z[k] for k in z.files}

def main():
 if not (HERE/'analysis/ANALYSIS_COMPLETE.json').exists():raise RuntimeError('Completed independent scores required')
 out=HERE/'analysis';colors={'native':'#0072B2','e1':'#009E73','geometry':'#D55E00'}
 fig,axes=plt.subplots(4,2,figsize=(13,16),layout='constrained')
 perframe=[]
 for i,(seq,attempt) in enumerate(NATIVE.items()):
  dirs={'native':OLD/'evaluation'/attempt,'e1':HERE/'evaluation'/f'e1_{seq}_b560_s43_a01','geometry':next(p for p in (OLD/'evaluation').glob('geometry_'+seq+'_*') if (p/'summary.json').exists())}
  native=load(dirs['native']/'scoring_poses.npz');gt=native['gt'][:,:3,3];origin=gt.mean(axis=0)
  # A fixed GT principal plane is shared by all methods, only for visualization.
  basis=np.linalg.svd(gt-origin,full_matrices=False)[2][:2].T
  projected=(gt-origin)@basis
  for j,alignment in enumerate(('SE3','Sim3')):
   ax=axes[i,j];ax.plot(projected[:,0],projected[:,1],color='black',lw=1.5,label='GT')
   for arm,d in dirs.items():
    state=load(d/'scoring_poses.npz')
    if not np.array_equal(state['rgb_indices'],native['rgb_indices']) or not np.array_equal(state['gt'],native['gt']):raise RuntimeError('Different scoring support')
    pred=state['predicted_raw'][:,:3,3];s,r,t=fit_alignment(pred,gt,alignment=='Sim3');aligned=s*(r@pred.T).T+t
    uv=(aligned-origin)@basis;ax.plot(uv[:,0],uv[:,1],color=colors[arm],lw=1,label=arm)
    errors=np.linalg.norm(aligned-gt,axis=1)
    perframe.extend(dict(sequence=seq,group=arm,alignment=alignment,rgb_index=int(k),ATE=float(e)) for k,e in zip(state['rgb_indices'],errors))
   ax.set_title(seq+' / final '+alignment+' alignment');ax.set_aspect('equal',adjustable='datalim');ax.set_xlabel('GT principal axis 1');ax.set_ylabel('GT principal axis 2');ax.grid(alpha=.2);ax.legend(fontsize=8)
 fig.suptitle('Final trajectories on identical GT support / one global alignment per trajectory')
 fig.savefig(out/'THREE_ARM_TRAJECTORIES.png',dpi=150);plt.close(fig)
 from evaluate_canary import write_csv
 write_csv(out/'FINAL_MATCHED_PER_FRAME_ATE.csv',perframe)
 fig,axes=plt.subplots(4,2,figsize=(13,14),layout='constrained')
 for i,seq in enumerate(NATIVE):
  for j,kind in enumerate(('SE3','Sim3')):
   ax=axes[i,j]
   for arm,color in colors.items():
    rows=[r for r in perframe if r['sequence']==seq and r['group']==arm and r['alignment']==kind]
    ax.plot([r['rgb_index'] for r in rows],[r['ATE'] for r in rows],label=arm,color=color,lw=1)
   ax.set_title(seq+' / final '+kind+' position error');ax.set_xlabel('Input RGB index');ax.set_ylabel('Error (GT convention m)');ax.grid(alpha=.2);ax.legend(fontsize=8)
 fig.savefig(out/'THREE_ARM_PER_FRAME_ATE.png',dpi=150);plt.close(fig)
 print(json.dumps(dict(status='PLOTS_CREATED',matched_per_frame_rows=len(perframe),GT_used_only_for_offline_evaluation=True)))

if __name__=='__main__':main()
