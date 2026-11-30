"""Seal observed process loss; never resume or retry a research condition."""
import datetime,subprocess
from dcs_utils import *
assert not any((ROOT/f).exists() for f in ['SCHEDULE_COMPLETE.json','SCHEDULE_STOPPED.json','EXPERIMENT_STOPPED.json'])
assert not (ROOT/'results/scoring').exists()
verify_lock(execution=True)
schedule=read(ROOT/'EXPERIMENT_START.json')['schedule'];outcomes=read(ROOT/'RUN_OUTCOMES.json')
assert len(outcomes)==19 and all(r['exit_code']==0 for r in outcomes)
for r in outcomes:
    folder=ROOT/'candidate/outputs'/run_id(r['window'],r['seed'],r['arm']);done=read(folder/'COMPLETE.json')
    assert done['frames']==64 and sha(folder/'trajectory.npz')==done['trajectory_sha256']
current=schedule[19];folder=ROOT/'candidate/outputs'/run_id(current['window'],current['seed'],current['arm'])
assert folder.exists() and (folder/'ATTEMPT.json').exists() and not (folder/'COMPLETE.json').exists()
progress=read(folder/'PROGRESS.json');assert progress['index']==17
evidence=dict(status='OBSERVED_EXTERNAL_PROCESS_LOSS',completed=19,interrupted_schedule_position=20,progress=progress,
    observed='Tool session for the local DCS runner became unavailable; no task-owned Windows Python or Linux trajectory process remained. Last complete BA log was call49 at input_index16. No native exception or exit status was captured.',
    host_boot_time_observed='2026-11-23 20:28:46 Asia/Shanghai',host_reboot_established=False,
    cause='Unknown. Process loss and partial files do not establish whether a user, another program, service, WSL environment or resource event caused it.',
    policy='First failure closes the queue. Do not rerun condition20 or execute remaining28 without a separately reviewed decision.',
    successful_trajectories_preserved=19,unstarted_trajectories=28,scientific_retries=0,GT_deserialized=False,remote_connections=0,
    utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
write(ROOT/'EXTERNAL_INTERRUPTION.json',evidence)
write(folder/'FAILURE.json',evidence)
outcomes.append(dict(current,exit_code=None,status='INTERRUPTED_PROCESS_LOSS',seconds=None,log='logs/'+folder.name+'.log'))
write(ROOT/'RUN_OUTCOMES.json',outcomes)
write(ROOT/'SCHEDULE_STOPPED.json',dict(status='STOPPED_EXTERNAL_PROCESS_LOSS',outcomes=outcomes,completed=19,interrupted=1,remaining=schedule[20:],GT_deserialized=False,remote_connections=0))
print('QUEUE_SEALED_19_COMPLETE_1_INTERRUPTED_28_UNSTARTED_NO_GPU_RETRY',flush=True)
