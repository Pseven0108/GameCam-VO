"""Bounded serial scheduling; stop on any error and never retry a completed run."""
import datetime,hashlib,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[2];TASK=ROOT/'candidate'
PY=sys.executable
plan=['BASE','A5','CONSISTENCY_A5','UNIFORM_A5']
frozen=json.loads((TASK/'reports/RUN_INPUT_FREEZE.json').read_text())
for entry in frozen['files']:
    p=pathlib.Path(entry['path'])
    if hashlib.sha256(p.read_bytes()).hexdigest()!=entry['sha256']:raise RuntimeError('Frozen input drift: '+str(p))
if json.loads((TASK/'configs/PROTOCOL.json').read_text())['order']!=plan:raise RuntimeError('Arm order drift')
if any(item['exit_code'] for item in json.loads((TASK/'reports/CPU_TEST_RECEIPT.json').read_text())['tests']):raise RuntimeError('CPU admission failed')
receipt=dict(order=plan,seed=43,attempts=[],remote_connections=0,automatic_retries=False,
    protocol_sha256=hashlib.sha256((TASK/'configs/PROTOCOL.json').read_bytes()).hexdigest())
target=TASK/'reports/SCHEDULE_RECEIPT.json'
if target.exists():raise FileExistsError(target)
def save():target.write_text(json.dumps(receipt,indent=2)+'\n')
save()
for arm in plan:
    row=dict(arm=arm,attempt='001',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='STARTED')
    receipt['attempts'].append(row);save()
    log=TASK/'reports'/f'RUN_{arm}_001.log'
    if log.exists():raise FileExistsError(log)
    print('START',arm,flush=True)
    with log.open('x') as f:
        code=subprocess.call([PY,str(TASK/'scripts/run_wsl.py'),'run_arm.py','--arm',arm,'--attempt','001'],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    row.update(exit_code=code,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='COMPLETE' if code==0 else 'FAILED')
    save()
    if code!=0:raise SystemExit(code)
    if not (TASK/'outputs'/f'{arm}_001/COMPLETE.json').exists():raise RuntimeError('Missing full trajectory completion receipt')
    print('COMPLETE',arm,flush=True)
receipt['status']='ALL_FOUR_COMPLETED';save()
