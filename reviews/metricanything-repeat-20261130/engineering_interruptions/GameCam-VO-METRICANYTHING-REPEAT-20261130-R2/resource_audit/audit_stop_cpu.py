"""Seal the resource interruption without GPU execution or trajectory scoring."""
import datetime
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, sha, localpath, save_table
from resource_guard import snapshot


def main():
    destination = ROOT / 'results/RESOURCE_STOP_AUDIT.json'
    if destination.exists():
        raise RuntimeError('Resource audit already sealed')
    protocol = read(ROOT / 'PROTOCOL.json')
    lock = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    input_lock = read(ROOT / 'INPUT_LOCK.json')
    outcomes = read(ROOT / 'OUTCOMES.json')
    stopped = read(ROOT / 'SCHEDULE_STOPPED.json')
    launch = read(ROOT / 'LAUNCH.json')
    task = outcomes[0]['task']
    out = ROOT / 'outputs' / task
    guard = read(out / 'RESOURCE_GUARD.json')
    attempt = read(out / 'ATTEMPT.json')
    progress = read(out / 'PROGRESS.json')
    samples = guard['samples']
    gi = 1024 ** 3
    checks = []

    def check(name, passed):
        checks.append(dict(check=name, passed=bool(passed)))
        if not passed:
            raise RuntimeError('Resource audit failed: ' + name)

    check('one planned first condition attempted', len(outcomes) == 1 and
          {k: outcomes[0][k] for k in protocol['schedule'][0]} == protocol['schedule'][0])
    check('engineering terminal with resource exit 96', outcomes[0]['status'] == 'ENGINEERING_FAILURE'
          and outcomes[0]['exit_code'] == 96 and read(out / 'TERMINAL.json')['status'] == 'ENGINEERING_FAILURE')
    check('23 remaining conditions preserved in original order', stopped['unstarted'] == protocol['schedule'][1:])
    check('zero complete trajectories', not list((ROOT / 'outputs').glob('*/COMPLETE.json')))
    check('zero sealed online trajectories', not list((ROOT / 'outputs').glob('*/ONLINE_SEAL.json')))
    check('no schedule completion or CPU score/diagnostic seal', not any((ROOT / f).exists() for f in
          ['SCHEDULE_COMPLETE.json', 'results/SCORING_COMPLETE.json', 'results/DIAGNOSTICS_COMPLETE.json']))
    check('guard launched above 8 GiB and triggered below 2 GiB',
          samples[0]['available_commit_bytes'] >= 8 * gi and samples[-1]['available_commit_bytes'] < 2 * gi
          and guard['status'] == 'STOPPED_THIS_STUDY_WORKER_BELOW_2GIB_HOST_COMMIT')
    check('guard records no system-setting changes or unrelated process termination',
          guard['system_settings_changed'] is False and guard['other_processes_terminated'] is False)
    check('protocol and all frozen execution sources unchanged', sha(ROOT / 'PROTOCOL.json') == lock['protocol_sha256']
          and all(sha(ROOT / r['path']) == r['sha256'] for r in lock['files']))
    check('all original locked inputs unchanged', all(sha(localpath(r['path'])) == r['sha256'] for r in input_lock['files']))
    pid = int(attempt['linux_worker_pid'])
    worker = subprocess.run(['wsl.exe', '-d', 'Ubuntu', '-u', 'lsuser', '--', 'ps', '-p', str(pid),
                             '-o', 'pid=,comm=,args='], capture_output=True, text=True, timeout=15)
    python_workers = subprocess.run(['wsl.exe', '-d', 'Ubuntu', '-u', 'lsuser', '--', 'ps',
                                     '-C', 'python,python3,python3.10', '-o', 'pid,ppid,comm,args'],
                                    capture_output=True, text=True, timeout=15)
    # A fresh, otherwise idle WSL invocation can reuse the old PID for ps itself.
    # Match executable/task identity as well as the numeric PID.
    identified_worker_live = any(ROOT.name in text and 'run_native.py' in text
                                 for text in [worker.stdout, python_workers.stdout])
    check('identified Linux study worker exited', worker.returncode in (0, 1)
          and python_workers.returncode in (0, 1) and not identified_worker_live)
    scheduler_pid = int(launch['scheduler_pid'])
    scheduler = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                               f'(Get-Process -Id {scheduler_pid} -ErrorAction SilentlyContinue | Measure-Object).Count'],
                              capture_output=True, text=True, timeout=15)
    check('identified Windows scheduler exited', scheduler.returncode == 0 and scheduler.stdout.strip() == '0')
    check('existing CPU entry and prior audits passed', read(ROOT / 'results/CPU_TESTS.json')['status'] == 'PASS'
          and read(ROOT / 'results/PRIOR_AUDIT_COMPLETE.json')['status'] == 'PASS')
    timeline = [dict(sample_index=i, nominal_elapsed_seconds=s['elapsed_seconds'],
                     committed_GiB=s['committed_bytes'] / gi, commit_limit_GiB=s['commit_limit_bytes'] / gi,
                     available_commit_GiB=s['available_commit_bytes'] / gi,
                     available_physical_GiB=s['available_physical_bytes'] / gi) for i, s in enumerate(samples)]
    save_table(ROOT / 'results/RESOURCE_COMMIT_TIMELINE.csv', timeline)
    minimum = min(s['available_commit_bytes'] for s in samples) / gi
    evidence = ['PROTOCOL.json', 'EXECUTION_CODE_LOCK.json', 'INPUT_LOCK.json', 'ENGINEERING_REVISION.json',
                'START.json', 'LAUNCH.json', 'OUTCOMES.json', 'SCHEDULE_STOPPED.json',
                'results/CPU_TESTS.json', 'results/PRIOR_AUDIT_COMPLETE.json', 'results/CPU_GEOMETRY_TEST.json',
                'results/INPUT_FEATURES_COMPLETE.json', 'results/INPUT_FEATURE_SUMMARY.csv',
                'results/RESOURCE_COMMIT_TIMELINE.csv', 'logs/scheduler.stdout.log', 'logs/scheduler.stderr.log',
                'logs/' + task + '.log']
    evidence += [f'outputs/{task}/{name}' for name in ['ATTEMPT.json', 'ENVIRONMENT.json', 'PROGRESS.json',
                                                       'SEED_RECEIPT.json', 'RESOURCE_GUARD.json', 'TERMINAL.json',
                                                       'native_config.yaml']]
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    result = dict(status='PASS_RESOURCE_STOP_AUDIT', scientific_status='RESOURCE_BLOCKED_NO_NEW_ACCURACY_RESULT',
                  audited_utc=now, checks=checks, planned_conditions=24, attempted_conditions=1,
                  complete_trajectories=0, engineering_interruptions=1, algorithm_failures=0, unstarted_conditions=23,
                  task=task, last_logged_input_index=progress['input_index'], last_logged_keyframes=progress['keyframes'],
                  condition_seconds=outcomes[0]['seconds'], initial_available_commit_GiB=timeline[0]['available_commit_GiB'],
                  minimum_sampled_available_commit_GiB=minimum, committed_increase_GiB=(samples[-1]['committed_bytes']-samples[0]['committed_bytes'])/gi,
                  commit_limit_GiB=timeline[0]['commit_limit_GiB'], post_stop_host_snapshot=snapshot(),
                  worker_pid=pid, scheduler_pid=scheduler_pid,
                  post_stop_pid_query=dict(returncode=worker.returncode, stdout=worker.stdout,
                                           python_inventory_returncode=python_workers.returncode,
                                           python_inventory_stdout=python_workers.stdout,
                                           identity_check='PID and study executable; PID alone may be reused'),
                  input_files_checked=len(input_lock['files']),
                  frozen_execution_files_checked=len(lock['files']), GT_scoring_executed=False, GPU_reruns_after_stop=0,
                  inference_or_training_added=False, scientific_settings_changed=False, remote_connections=0,
                  root_cause='Host commit headroom exhausted during initialization; exact allocation owner or operation not established.',
                  sampling_note='elapsed_seconds in original guard is a nominal one-second sample index, not a high-resolution timestamp.',
                  evidence=[dict(path=f, sha256=sha(ROOT / f)) for f in evidence])
    write(destination, result)
    report = f'''# MetricAnything 24组复验：恢复版资源中断审查

2026-11-30，Asia/Shanghai。

本次恢复未得到新的完整轨迹。R2首组 Day BASE seed44 在初始化期间触发主机提交内存保护，调度器按协议停止；本阶段仍未完成，不进行精度评分或算法收益判断。

| 项目 | 记录 |
| --- | --- |
| 计划条件 | 四个既有VIPER窗口 × BASE/MA × seed44/45/46，共24组 |
| 已尝试 / 完整成功 / 尚未启动 | 1 / 0 / 23 |
| 中断分类 | 工程资源中断，退出码96；不是已证实的算法失效 |
| 最后输入记录 | 索引{progress['input_index']}，即已记录{progress['input_index'] + 1}张输入，{progress['keyframes']}个关键帧 |
| 首组耗时 | {outcomes[0]['seconds']:.2f}秒 |
| 启动采样提交内存余量 | {timeline[0]['available_commit_GiB']:.3f} GiB |
| 最低采样提交内存余量 | {minimum:.3f} GiB；低于2 GiB保护线 |
| 系统提交上限 | {timeline[0]['commit_limit_GiB']:.3f} GiB |
| 已封存在线轨迹 / 完整轨迹 | 0 / 0 |
| GT精度评分 / 后验几何关联分析 | 未执行 / 未执行 |

启动检查达到既定8 GiB门槛，但该门槛不能保证初始化峰值可容纳。保护器只向本实验ATTEMPT记录的Linux工作进程发送终止信号；该工作进程及Windows调度器均已核实退出。原生日志最后为 `FRAME 11 KF 12`；配置warmup为12，未形成在线轨迹封存。没有已完成的BA调用日志，不能由此定位具体内存分配操作。

本次监测证明系统提交内存余量不足。它没有单独测量每个进程的提交增量，不能据此认定某个观测器、CUDA算子或其他应用是根因。原生扩展、科学配置、全部{len(lock['files'])}个冻结执行源码和{len(input_lock['files'])}个锁定输入均保持一致；未改变系统设置或终止无关程序。

已有CPU工作仍然保留：5项准入检查通过、256帧先验支持和值审计通过、CPU几何解析检查通过，以及256帧无GT输入特征。它们证明输入合同和诊断实现的相应性质，不能替代24组运动误差复验。历史seed43属于父先导实验，未混入本次结果，也未改写其原门槛判定。

依据已封存的工程协议 `maximum_further_resource_retries=0`，本次停止后不追加GPU重试。输入、日志、资源采样和23组未启动清单均保留。需要先解决本机峰值提交内存条件，再单独确定后续执行方式；当前没有运行中的本实验任务。

证据：`results/RESOURCE_STOP_AUDIT.json`、`results/RESOURCE_COMMIT_TIMELINE.csv`、`SCHEDULE_STOPPED.json`、首组 `RESOURCE_GUARD.json`。本审查不是24组实验完成报告，没有新的Day/Rain收益复现结论，也没有接受/回退模块结果。
'''
    (ROOT / 'RESOURCE_STOP_REVIEW.md').write_text(report, encoding='utf-8')
    status = f'''# MetricAnything 多种子复验执行状态

2026-11-30，Asia/Shanghai。

状态：R2因主机提交内存不足已停止。当前没有运行中的本实验工作进程或调度器。

计划24组；尝试1组，完整成功0组，工程中断1组，其余23组未启动。首组Day BASE seed44最后记录输入索引11（12张输入、12个关键帧），约18.31秒后内存保护退出96。提交内存余量由{timeline[0]['available_commit_GiB']:.3f} GiB降至{minimum:.3f} GiB，触发2 GiB保护线。

已经保留：父尝试的资源中断记录；本R2的START、LAUNCH、OUTCOMES、SCHEDULE_STOPPED、逐输入日志、资源采样、终态及输入/代码锁。CPU准入5项、256帧先验审计、CPU几何解析测试与256帧无GT输入特征仍保留。停止后复核全部{len(input_lock['files'])}个输入及{len(lock['files'])}个冻结执行文件一致。

没有新完整轨迹、GT精度评分、后验几何关联结果或收益复现结论。原有seed43结果未混入新增实验。没有接受/回退实现、训练、独立窗口36组实验或远端操作。

按既定最大进一步资源重试次数为0的约束，停止后不再追加GPU重试。详见 `RESOURCE_STOP_REVIEW.md` 和 `results/RESOURCE_STOP_AUDIT.json`。本阶段未完成。
'''
    (ROOT / 'EXECUTION_STATUS.md').write_text(status, encoding='utf-8')
    print(json.dumps({k: result[k] for k in ['status', 'scientific_status', 'planned_conditions', 'attempted_conditions',
          'complete_trajectories', 'unstarted_conditions', 'initial_available_commit_GiB', 'minimum_sampled_available_commit_GiB',
          'input_files_checked', 'frozen_execution_files_checked']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
