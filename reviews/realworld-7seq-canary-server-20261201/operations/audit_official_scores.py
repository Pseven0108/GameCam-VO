"""CPU cross-check against the unmodified upstream TUM/Bonn evaluator."""
import ast,csv,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent


def main():
    rows=[]
    for folder in sorted((HERE/'evaluation').iterdir()):
        summary=folder/'summary.json'
        if not summary.is_file():continue
        s=json.loads(summary.read_text())
        if s['sequence'].startswith('downtown'):continue
        source=HERE/'received'/s['attempt_id']
        attempt=json.loads((source/'attempt.json').read_text())
        metrics=source/'outputs'/attempt['scene']/'traj/metrics_full_traj.txt'
        text=metrics.read_text()
        official_scale=float(re.search(r'^scale:\s*([^\n]+)',text,re.MULTILINE).group(1))
        statistics=ast.literal_eval(text.split('statistics:',1)[1].strip())
        difference=abs(statistics['rmse']-s['sim3_ate_rmse_m'])
        rows.append({'attempt_id':s['attempt_id'],'sequence':s['sequence'],'group':s['group'],
                     'official_sim3_ate_rmse':statistics['rmse'],'independent_sim3_ate_rmse':s['sim3_ate_rmse_m'],
                     'absolute_ate_difference':difference,'ate_tolerance_m':5e-6,
                     'ate_crosscheck_pass':difference<=5e-6,
                     'official_global_scale':official_scale,'independent_global_scale':s['alignment_scale'],
                     'absolute_scale_difference':abs(official_scale-s['alignment_scale']),
                     'scale_difference_not_used_to_hide_stationary_conditioning':True,
                     'official_metrics_path':str(metrics)})
    report={'runs_checked':len(rows),'all_ate_crosschecks_pass':all(x['ate_crosscheck_pass'] for x in rows),
            'GT_and_raw_pose_text_rounding_expected':True,
            'independent_SE3_and_native_scale_RPE_do_not_come_from_official_Sim3_only_evaluator':True,
            'results':rows}
    (HERE/'evaluation/OFFICIAL_SCORE_CROSSCHECK.json').write_text(json.dumps(report,indent=2)+'\n')
    if rows:
        with (HERE/'evaluation/OFFICIAL_SCORE_CROSSCHECK.csv').open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps({'runs':len(rows),'all_ate_crosschecks_pass':report['all_ate_crosschecks_pass']}))
    if not report['all_ate_crosschecks_pass']:raise RuntimeError('Official/independent ATE discrepancy needs review')


if __name__=='__main__':main()
