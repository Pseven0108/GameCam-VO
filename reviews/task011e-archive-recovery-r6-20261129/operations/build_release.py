"""Freeze a separately authorized R6 IO-only continuation of the first 50 jobs."""
import ast
import hashlib
import json
import pathlib
import shutil

BASE = pathlib.Path(__file__).resolve().parent
TASK = BASE / 'repo/experiments/TASK011E'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, value):
    p.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def replace(p, old, new, count=1):
    s = p.read_text(encoding='utf-8')
    if s.count(old) != count:
        raise RuntimeError('Source drift: ' + str(p) + ' ' + repr(old))
    p.write_text(s.replace(old, new), encoding='utf-8')


def main():
    if (BASE / 'PREPARATION.json').exists():
        raise FileExistsError('Never restage a sealed R6 release')
    prep = json.loads((BASE / 'PREPARATION_DRAFT.json').read_text())
    inv = json.loads((BASE / 'R5_SEALED_SUCCESS_INVENTORY.json').read_text())
    registry = dict(inv, stage='TASK011E_STORAGE_RESUME_R4', reuse_only_verified_successes=True,
                    automatic_retry=False)
    write(TASK / 'configs/RESUME_REGISTRY.json', registry)
    identity = json.loads((TASK / 'configs/ATTEMPT_IDENTITY.json').read_text())
    previous = identity['attempt_id']
    identity.update(attempt_id=prep['attempt_id'], snapshot_relative_root='fixed_state/snapshots/' + prep['attempt_id'],
        recovery_from=previous, failed_job=prep['first_job'], successful_jobs_recomputed=0,
        shutdown_after_stage=False, archive_wait_hard_limit_seconds=1800, archive_wait_stall_seconds=900,
        archive_wait_requires_actual_progress=True)
    write(TASK / 'configs/ATTEMPT_IDENTITY.json', identity)
    auth = TASK / 'intake/ARCHIVE_RECOVERY_AUTHORIZATION_R6.txt'
    auth.write_text('2026-11-29 Asia/Shanghai\nUser: 修复然后继续实验\n'
        'Repair only archival I/O. Preserve R1-R5 failures and 50 successes. Create one independent R6 retry of job51, '
        'then continue the remaining frozen285 plan serially. No new seeds/windows/parameters/BA/CUDA changes; '
        'preserve10GiB and buffer500, stride1,640x360. No automatic model retry and no shutdown.\n', encoding='utf-8')
    p = TASK / 'authorization.py'
    marker = "x.get('archive_recovery_authorization_sha256')==sha(TASK/'intake/ARCHIVE_RECOVERY_AUTHORIZATION.txt'),"
    replace(p, marker, marker + "\n        x.get('archive_recovery_r6_authorization_sha256')==sha(TASK/'intake/ARCHIVE_RECOVERY_AUTHORIZATION_R6.txt'),")
    p = TASK / 'resume_support.py'
    replace(p, "registry['approved_reuse_prefix']!=35", "registry['approved_reuse_prefix']!=50")
    replace(p, 'plan[:35]', 'plan[:50]', 2)
    replace(p, 'plan[35]', 'plan[50]')
    replace(p, 'exact first35', 'exact first50')
    # The writer, collector, native binding and algorithm code remain unchanged.
    for n in ['backpressure_repair.py', 'test_backpressure_repair.py']:
        shutil.copyfile(BASE / n, TASK / n)
    p = TASK / 'archive_contract.py'
    s = p.read_text()
    start = s.index('def wait_for_archive_space(')
    s = s[:start] + 'from backpressure_repair import wait_for_archive_space\n'
    p.write_text(s)
    # Preserve legacy tests in original_r5_source; test the new exact-prefix contract independently.
    p = TASK / 'test_recovery_prefix.py'
    s = p.read_text().replace('range(36)', 'range(51)').replace('n==35', 'n==50')
    s = s.replace('approved_reuse_prefix=35', 'approved_reuse_prefix=50').replace("key_035", "key_050")
    s = s.replace('test_exact35_prefix_passes', 'test_exact50_prefix_passes').replace(')),35)', ')),50)')
    s = s.replace("['approved_reuse_prefix']=36", "['approved_reuse_prefix']=51").replace("250)", "235)")
    p.write_text(s)
    protected = ['native_driver.py', 'collect_snapshots.py', 'uniform_control.py', 'runtime.py',
        'native_binding.py', 'process_launcher.py', 'spawn_supervisor.py', 'stream_snapshot_io.py',
        'run_end_to_end.py', 'cache_priors.py', 'fixed_state_replay.py']
    checks = []
    for n in protected:
        if sha(TASK / n) != sha(BASE / 'original_r5_source' / n):
            raise RuntimeError('Unapproved scientific/native IO change: ' + n)
        checks.append(dict(path=n, sha256=sha(TASK / n), unchanged=True))
    # The frozen algorithm configuration bytes and exact execution order are retained.
    locks = json.loads((TASK / 'configs/IMPLEMENTATION_LOCK.json').read_text())
    if 'backpressure_repair.py' not in {x['path'] for x in locks['files']}:
        locks['files'].append(dict(path='backpressure_repair.py'))
    for row in locks['files']:
        row.update(bytes=(TASK / row['path']).stat().st_size, sha256=sha(TASK / row['path']))
    write(TASK / 'configs/IMPLEMENTATION_LOCK.json', locks)
    protocol = json.loads((TASK / 'configs/FROZEN_EXPERIMENT_PROTOCOL.json').read_text())
    for row in protocol['files']:
        row.update(bytes=(TASK / row['path']).stat().st_size, sha256=sha(TASK / row['path']))
    protocol.update(archive_recovery_attempt=prep['attempt_id'], scientific_protocol_changed=False)
    write(TASK / 'configs/FROZEN_EXPERIMENT_PROTOCOL.json', protocol)
    grant = json.loads((TASK / 'RUNTIME_AUTHORIZATION.json').read_text())
    prior = {x['job_key'] for x in registry['reused_jobs']}
    grant.update(approved_job_keys=[k for k in grant['approved_job_keys'] if k not in prior],
        attempt_id=prep['attempt_id'], user_authorization_reference='2026-11-29 修复然后继续实验',
        archive_recovery_r6_authorization_sha256=sha(auth),
        resume_registry_sha256=sha(TASK / 'configs/RESUME_REGISTRY.json'),
        attempt_identity_sha256=sha(TASK / 'configs/ATTEMPT_IDENTITY.json'),
        protocol_sha256=sha(TASK / 'configs/FROZEN_EXPERIMENT_PROTOCOL.json'), successful_jobs_to_recompute=0)
    if len(grant['approved_job_keys']) != 235 or prep['first_job'] not in grant['approved_job_keys']:
        raise RuntimeError('New grant must contain exactly the remaining235 frozen jobs')
    write(TASK / 'RUNTIME_AUTHORIZATION.json', grant)
    for p in TASK.glob('*.py'):
        ast.parse(p.read_text())
    prep.update(scientific_files=checks, prepared_only=True, successful_jobs_recomputed=0)
    write(BASE / 'PREPARATION.json', prep)
    print(json.dumps(prep, indent=2))


if __name__ == '__main__':
    main()
