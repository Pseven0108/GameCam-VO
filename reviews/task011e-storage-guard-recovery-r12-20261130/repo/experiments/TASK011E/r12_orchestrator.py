"""Isolated R12 continuation: one explicit retry, then frozen order, stop-on-failure."""
import argparse
import csv
import json
import shutil
import subprocess
import time
from pathlib import Path

from common import TASK, dump
from authorization import require_approved_runtime
from run_end_to_end import (validate_plan, verify_terminal, execute_job,
                            checkpoint)
from resume_support import verify_reused_successes
from offline_environment import install_runtime_environment


def _resource_preflight(task, retry_job, approval):
    if shutil.disk_usage(task).free < 10 * 1024**3:
        raise RuntimeError("STORAGE_BLOCKED: below the frozen 10 GiB floor")
    if shutil.disk_usage('/dev/shm').free < 8 * 1024**3:
        raise RuntimeError("SHM_BLOCKED: below the approved 8 GiB gate")
    gpu = subprocess.check_output(
        ['nvidia-smi', '--query-gpu=name,memory.free', '--format=csv,noheader,nounits'],
        text=True).strip()
    if '3090' not in gpu or int(gpu.rsplit(',', 1)[1].strip()) < 23000:
        raise RuntimeError('GPU_BLOCKED: expected idle RTX 3090 with at least 23,000 MiB free')
    if subprocess.check_output(
            ['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'],
            text=True).strip():
        raise RuntimeError('GPU_BUSY: do not compete with or terminate another process')
    identity = json.loads((task/'configs/ATTEMPT_IDENTITY.json').read_text())
    receiver = json.loads((task/'ARCHIVE_RECEIVER.json').read_text())
    if receiver.get('attempt_id') != identity['attempt_id'] or time.time()-receiver.get('when_unix', 0) > 30:
        raise RuntimeError('ARCHIVE_RECEIVER_BLOCKED: R12 heartbeat missing or stale')
    authorization = require_approved_runtime(approval, 'END_TO_END', retry_job['job_key'])
    from native_binding import verify_candidate_identity, verify_upstream_source
    source = verify_upstream_source()
    extension = verify_candidate_identity()
    return dict(status='PASS', gpu=gpu,
                disk_free_bytes=shutil.disk_usage(task).free,
                shm_free_bytes=shutil.disk_usage('/dev/shm').free,
                attempt_id=identity['attempt_id'], retry_job=retry_job['job_key'],
                frozen_source_root=str(source), candidate_extension=str(extension),
                frozen_source_and_extension_identity='PASS',
                R6_failure_preserved=True,
                approved_job_count=len(authorization['approved_job_keys']),
                automatic_retry=False, shutdown=False, when_unix=time.time())


def _validate_reused_prefix(plan):
    registry = json.loads((TASK/'configs/RESUME_REGISTRY.json').read_text())
    expected = [j['job_key'] for j in plan[:139]]
    if registry.get('approved_reuse_prefix') != 139:
        raise RuntimeError('R12 must reuse exactly the first 139 frozen jobs')
    if [r['job_key'] for r in registry.get('reused_jobs', [])] != expected:
        raise RuntimeError('R12 reuse registry is not the exact frozen prefix')
    if registry.get('next_failed_job') != plan[139]['job_key']:
        raise RuntimeError('R12 retry target is not frozen order 140')
    report = verify_reused_successes(TASK)
    if len(report) != 139:
        raise RuntimeError('R12 did not verify all139 sealed terminals')
    return [j['job_key'] for j in plan[:139]]


def _validate_caches(task):
    from cache_validation import validate_cache
    windows = list(dict.fromkeys(job['window'] for job in validate_plan()))
    if len(windows) != 19:
        raise RuntimeError('Frozen input plan no longer has 19 windows')
    results = [validate_cache(window) for window in windows]
    return dict(status='ALL_19_REVERIFIED', windows=len(results),
                model_forwards_this_attempt=0, metric3d_rerun=False)


def main():
    install_runtime_environment(TASK)
    parser = argparse.ArgumentParser()
    parser.add_argument('--approval', required=True)
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args()
    approval = Path(args.approval).resolve()
    plan = validate_plan()
    if len(plan) != 285:
        raise RuntimeError('Frozen 285-job plan changed')
    retry_job = plan[139]
    identity = json.loads((TASK/'configs/ATTEMPT_IDENTITY.json').read_text())
    if identity.get('retry_target_job') != retry_job['job_key']:
        raise RuntimeError('R12 retry target is not the sealed R11 failure at order 140')
    if identity.get('retry_limit_for_target') != 1:
        raise RuntimeError('R12 permits exactly one new attempt for the R11 failure')

    reused = _validate_reused_prefix(plan)
    cache_receipt = _validate_caches(TASK)
    dump(TASK/'R12_REUSED_PREFIX_VERIFICATION.json',
         dict(status='PASS', reused_terminals=len(reused), reused_complete=134,
              reused_initialization_failed=5, jobs=reused,
              cache_receipt=cache_receipt, when_unix=time.time()))
    preflight = _resource_preflight(TASK, retry_job, approval)
    dump(TASK/'R12_FINAL_PREFLIGHT.json', preflight)
    print('R12_PREFLIGHT_PASS', json.dumps(preflight), flush=True)
    if args.preflight_only:
        return

    terminal_count = len(reused)
    for job in plan[139:]:
        order = int(job['order'])
        existing = verify_terminal(job)
        if existing:
            if existing.get('status') == 'ENGINEERING_FAILURE':
                raise RuntimeError('R12 failed job already has a terminal; no retry')
            continue
        if job['job_key'] not in json.loads(approval.read_text())['approved_job_keys']:
            raise PermissionError('Job is outside R12 runtime authorization')
        result = execute_job(job, str(approval))
        terminal_count += 1
        print('R12_TERMINAL', order, job['job_key'], result['status'], flush=True)
        if order == 140 or order % 5 == 0 or result['status'] == 'ENGINEERING_FAILURE':
            checkpoint(plan, order,
                       'STOPPED' if result['status'] == 'ENGINEERING_FAILURE' else 'RUNNING')
        if result['status'] == 'ENGINEERING_FAILURE':
            dump(TASK/'BATCH_STOPPED.json', dict(status='STOPPED',
                 error='R12 engineering failure; preserve attempt; no automatic retry or skip',
                 failed_job=job['job_key'], automatic_retry=False,
                 R6_failure_preserved=True, shutdown=False, when_unix=time.time()))
            raise RuntimeError('R12 stopped after engineering failure; no automatic retry/skip')

    checkpoint(plan, 285, 'ALL_285_TERMINAL')
    dump(TASK/'BATCH_TERMINAL.json', dict(status='ALL_285_TERMINAL',
         planned=285, reused_complete=134, reused_algorithm_failures=5, new_attempts=146,
         R6_failed_attempt_preserved=True, automatic_retries=0,
         FSR_runs=0, shutdown=False, finished_unix=time.time()))
    print('R12_ALL_285_TERMINAL', flush=True)


if __name__ == '__main__':
    main()
