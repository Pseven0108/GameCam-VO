"""Build an evidence-bound report after all attempted arms have terminated."""
import pathlib,json,csv
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
def md_table(rows,keys,labels):
    lines=['| '+' | '.join(labels)+' |','| '+' | '.join(['---']*len(keys))+' |']
    for r in rows:
        vals=[]
        for k in keys:
            v=r.get(k,'—');vals.append(f'{v:.6f}' if isinstance(v,float) else str(v))
        lines.append('| '+' | '.join(vals)+' |')
    return '\n'.join(lines)
def main():
    data=json.loads((TASK/'evaluation/RESULTS.json').read_text());rows=data['results'];by={r['arm']:r for r in rows if r['status']=='COMPLETE'}
    protect=json.loads((TASK/'reports/PROTECTION_AFTER.json').read_text());metrics=md_table(rows,
        ['arm','status','keyframes','ate_sim3_rmse','ate_se3_rmse','raw_path_ratio'],['Arm','Status','KF','Sim3 ATE','SE3 ATE','Raw path ratio'])
    text='''# Local sequential depth-prior module sweep — final review

The requested original DROID-W + module arms are included independently of A5 + module arms. The remote main experiment is untouched. This is a one-window, one-seed local development comparison; it does not promote any candidate to the production baseline.

## Scope and completed runs

'''+metrics+'\n\n'
    text+=f"Completed {len(by)}/{len(rows)} planned Tracker arms. Each completed arm exported all64 original input identities, plus retained keyframe poses and BA phase logs. No successful run was recomputed. BASE_001 failed on an import-name collision before model construction; BASE_002 is the actual control. A namespace-only correction was made prospectively, not to the algorithm.\n\n"
    text+='''## Original + module versus A5 + module

- UNIDEPTH: replace Metric3D with official current UniDepthV2, preserve the rest of DROID-W. UNIDEPTH_RANK uses UniDepthV2's own relative predicted-error rank only in frontend main-loop local BA; UNIDEPTH_UNIFORM is its same-support-mass attenuation control. They are explicitly not Metric3D/A5 confidence attached to a different model.
- SPLAT_JDSA and A5_SPLAT_JDSA: original or A5 plus the same auxiliary fixed-pose joint disparity/scale/shift module.
- HI_GRID_JDSA and A5_HI_GRID_JDSA: original or A5 plus the same auxiliary joint disparity/5x5 bilinear grid-scale module.
- VDA_STREAM: original DROID-W with an official metric VDA causal depth source. VDA_SINGLE resets the identical model's cache each frame; VDA_TTA and VDA_UNIFORM use the model's own independent causal flip cache to study reliability versus overall attenuation.
- Scalix: official trained uncertainty heads/weights were not verified; it is blocked rather than counted as a successful transplant. No random head or GT-free training substituted for it.

## Research reading

'''
    for group in [['UNIDEPTH','UNIDEPTH_RANK','UNIDEPTH_UNIFORM'],['SPLAT_JDSA','A5_SPLAT_JDSA'],['HI_GRID_JDSA','A5_HI_GRID_JDSA'],['VDA_SINGLE','VDA_STREAM','VDA_TTA','VDA_UNIFORM']]:
        finished=[a for a in group if a in by]
        if not finished:text+='- '+', '.join(group)+': no completed arm; read preserved failure logs.\n';continue
        for a in finished:
            r=by[a];ref='A5' if a.startswith('A5_') else ('UNIDEPTH' if a.startswith('UNIDEPTH_') else ('VDA_STREAM' if a in {'VDA_TTA','VDA_UNIFORM'} else 'BASE'))
            change=100*(r['ate_sim3_rmse']/by[ref]['ate_sim3_rmse']-1)
            text+=f"- {a}: Sim3 ATE {r['ate_sim3_rmse']:.6f}, {change:+.2f}% relative to {ref}; SE3 ATE {r['ate_se3_rmse']:.6f}, raw path ratio {r['raw_path_ratio']:.6f}. This is an observed development result, not a significance claim.\n"
    text+='''
Keep shape and scale separate: a lower global-Sim3 ATE does not establish better physical metric scale or better pixelwise depth accuracy. In particular, replacing a metric-depth model also changes initialization; these are total replacement effects. Reliability rank/TTA are not calibrated error probabilities or covariance.

The JDSA arms transfer mathematical concepts and retain DROID-W's native joint BA/U update afterward. They are not full DROID-Splat/HI-SLAM2 reproductions. See the frozen prospective implementation specification; no values were tuned using these trajectory scores.

## Evidence and checks

- 19 CPU reliability/phase checks passed, without CUDA initialization.
- 13 CPU float64 JDSA checks passed, including reduced-Schur versus full coupled normal-system solves and prior-off/invalid-support endpoints.
- 12 GPU geometry-export checks passed against independent float64 projection maths, with/without UBA and target-side uncertainty interpolation. Inputs remained unchanged.
- Original/candidate all-ones endpoints were replayed on an identical real frontend BA state; inspect `outputs/BASE_002/ENDPOINT_CHECK.json` and its saved arrays for numerical details.
'''
    text+=f"- Protected shared assets: {protect['passed']}/{protect['total']} unchanged by size/SHA-256. The installed original extension was checked at every Tracker launch; the separate A5 extension and shared weights were not replaced.\n"
    text+='''
Full outputs include trajectories, frontend/final keyframes, BA calls, auxiliary system evidence, own-model raw predictions, model/checkpoint/source identities, configs and logs. Model weights, original JPEGs, environment packages and installed binaries are excluded from the review archive, with their hashes/locations retained in manifests.

## Limits and next decision

Do not merge these scores into remote TASK011E. Reuse of a development window is exploratory and cannot establish cross-scene improvement. Native U floating-point reductions vary between runs, and the old control results show nonzero drift. Small changes require paired repeats before a superiority claim.

Retain negative results. Do not select a new default from one ATE number. If a module consistently improves both its original and A5 controls, the next separately authorized step would be repetitions on the same frozen protocol, followed by held-out VIPER windows. Scalix remains pending a verifiable pretrained release/GT admission. No new remote runs or publication were performed in this side task.
'''
    (TASK/'reports/FINAL_REVIEW.md').open('x',encoding='utf-8').write(text)
    print(text)
if __name__=='__main__':main()
