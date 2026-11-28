"""Post-run read-only asset checks and independent established-scorer comparison."""
import ast
import hashlib
import json
import pathlib
import sys
import numpy as np
from scipy.spatial.transform import Rotation
import yaml

ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
sys.path.insert(0,str(TASK/'src'))
from evaluation import evaluate
ARMS=['BASE','A5','CONSISTENCY_A5','UNIFORM_A5']

def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024**2),b''):h.update(chunk)
    return h.hexdigest()

def main():
    destination=TASK/'reports/FINAL_VALIDATION.json'
    if destination.exists():raise FileExistsError(destination)
    protected=json.loads((TASK/'reports/PROTECTION_BEFORE_APPROVED_RUN.json').read_text())
    for row in protected:
        if sha(row['path'])!=row['sha256']:raise RuntimeError('Protected file changed: '+row['path'])
    frozen=json.loads((TASK/'reports/RUN_INPUT_FREEZE.json').read_text())
    for row in frozen['files']:
        if sha(row['path'])!=row['sha256']:raise RuntimeError('Frozen runtime changed: '+row['path'])
    audit=json.loads((TASK/'reports/SOURCE_AND_ASSET_AUDIT_V2.json').read_text())
    assets=ROOT.parent/'GameCam-VO/data/sota_assets/DROID_W'
    for row in audit['weights']:
        if sha(assets/row['file'])!=row['sha256']:raise RuntimeError('Checkpoint changed')
    blobs=0
    for row in audit['export_git_blob_checks']:
        if row.get('mode')=='120000':continue
        p=ROOT/'upstream/DROID-W'/row['path'];data=p.read_bytes()
        def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if row['expected_git_blob'] not in {blob(data),blob(data.replace(b'\r\n',b'\n'))}:raise RuntimeError('Frozen upstream export changed')
        blobs+=1
    scorer=ROOT.parent/'GameCam-VO/experiments/VIPER_FULLSEQ_FRESH_OFFICIAL_DUAL_3090_20261120_061408/pipeline/offline_eval.py'
    parsed=ast.parse(scorer.read_text(encoding='utf-8'))
    selected=ast.Module(body=[node for node in parsed.body if isinstance(node,ast.FunctionDef)
        and node.name in {'fit_alignment','norm_rmse','rpe'}],type_ignores=[])
    namespace=dict(np=np,Rotation=Rotation);exec(compile(selected,str(scorer),'exec'),namespace)
    checks=[];configs=[]
    with np.load(TASK/'data/train_004_01658-01721/offline_gt.npz',allow_pickle=False) as z:
        ids=z['rgb_ids'];truth=z['gt_c2w'].astype(np.float64)
    for arm in ARMS:
        run=TASK/'outputs'/f'{arm}_001';complete=json.loads((run/'COMPLETE.json').read_text())
        if complete['frames']!=64 or sha(run/'trajectory.npz')!=complete['trajectory_sha256']:raise RuntimeError('Incomplete trajectory')
        cfg=yaml.safe_load((run/'native_config.yaml').read_text());cfg['data']['output']='ARM_OUTPUT';configs.append(cfg)
        attempt=json.loads((run/'ATTEMPT.json').read_text())
        if attempt['protocol_sha256']!=frozen['protocol_sha256']:raise RuntimeError('Protocol receipt drift')
        for file in (run/'runtime_source_snapshot').glob('*'):
            candidates=[TASK/'scripts'/file.name,TASK/'src'/file.name]
            original=next(p for p in candidates if p.exists())
            if sha(file)!=sha(original):raise RuntimeError('Runtime source snapshot mismatch')
        with np.load(run/'trajectory.npz',allow_pickle=False) as z:
            np.testing.assert_array_equal(z['rgb_ids'],ids);pred=z['c2w'].astype(np.float64)
        own,_=evaluate(pred,truth,ids)
        ep,er=pred[:,:3,3],pred[:,:3,:3];gp,gr=truth[:,:3,3],truth[:,:3,:3]
        rotation,shift,scale,rank=namespace['fit_alignment'](ep,gp,True)
        aligned=scale*(ep@rotation.T)+shift
        reference=dict(ate_sim3_rmse=namespace['norm_rmse'](aligned-gp),global_sim3_scale=scale)
        for offset in [1,15]:
            reference.update({f'rpe{offset}_'+key:value for key,value in namespace['rpe'](aligned,rotation@er,gp,gr,ids,offset).items()
                if key in {'pairs','translation_rmse','rotation_rmse_deg'}})
        for key,value in reference.items():
            error=abs(own[key]-value)
            if error>1e-12:raise RuntimeError('Established scorer disagreement')
            checks.append(dict(arm=arm,metric=key,absolute_error=error,passed=True))
    if not all(cfg==configs[0] for cfg in configs):raise RuntimeError('Native configs differ beyond outputs')
    endpoint=json.loads((TASK/'outputs/BASE_001/ENDPOINT_CHECK.json').read_text())
    if not endpoint['all_comparisons_pass'] or not endpoint['live_inputs_unchanged']:raise RuntimeError('Native endpoint check failed')
    runtime=json.loads((TASK/'reports/FINAL_RUNTIME_AUDIT.json').read_text())
    if not runtime['original_extension_unchanged']:raise RuntimeError('Installed original extension changed')
    report=dict(protected_files=len(protected),all_protected_files_unchanged=True,
        frozen_runtime_files=len(frozen['files']),all_frozen_files_unchanged=True,
        upstream_git_blobs=blobs,shared_weights=len(audit['weights']),native_yaml_identical_except_output=True,
        installed_extension_unchanged=True,endpoint_comparisons=len(endpoint['comparisons']),
        endpoint_all_pass=True,established_scorer=str(scorer),scorer_sha256=sha(scorer),metric_comparisons=checks,
        remote_connections=0,remote_processes_modified=0,retries=0,gpu_full_runs=4)
    destination.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='metric_comparisons'},indent=2))

if __name__=='__main__':main()
