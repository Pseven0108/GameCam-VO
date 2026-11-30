"""Package the original review ZIP and expanded evidence using existing helpers."""
import hashlib
import json
import pathlib
import sys
import zipfile
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import read, write, sha, plan, verify_lock, save_table, load

NAME = 'GAMECAM_METRICANYTHING_REPEATABILITY_24_REVIEW_20261130.zip'


def main():
    assert read(ROOT / 'results/COMPLETE_STUDY_REVIEW.json')['status'] == 'PASS'
    assert read(ROOT / 'results/REPORT_REPEAT_COMPLETE.json')['status'] == 'COMPLETE'
    verify_lock()
    for row in read(ROOT / 'EXECUTION_CODE_LOCK.json')['files']:
        assert sha(ROOT / row['path']) == row['sha256']
    helpers = load('existing_review_packaging_helpers', ROOT.parent / 'GameCam-VO-METRICANYTHING-PRIOR-PILOT-20261130-R2/build_delivery.py')
    copy = helpers.copy
    p = plan()
    delivery = ROOT / 'deliveries'
    delivery.mkdir(exist_ok=True)
    expanded = delivery / 'expanded'
    expanded.mkdir(exist_ok=False)
    for file in sorted(ROOT.iterdir()):
        if file.is_file() and file.suffix in {'.py', '.json', '.md'}:
            copy(file, expanded / file.name)
    for folder in ['results', 'logs', 'trajectory_exports', 'resource_audit', 'reference_sources', 'figures']:
        for file in sorted((ROOT / folder).rglob('*')):
            if file.is_file() and file.suffix in {'.csv', '.json', '.log', '.jsonl', '.md', '.yaml', '.yml', '.py', '.png', '.svg', '.pdf'}:
                copy(file, expanded / file.relative_to(ROOT))
    retained = {}

    def retain(path, reason):
        path = pathlib.Path(path)
        retained[str(path)] = dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path), reason=reason)

    for run in sorted((ROOT / 'outputs').iterdir()):
        if not run.is_dir():
            continue
        for file in sorted(run.rglob('*')):
            if not file.is_file() or file.suffix not in {'.json', '.jsonl', '.npz', '.yaml'}:
                continue
            if file.name in {'keyframe_state.npz', 'frontend_state.npz'}:
                retain(file, 'Original dense map/U retained locally with exact hash; all corresponding poses included.')
                with np.load(file, allow_pickle=False) as d:
                    target = expanded / file.relative_to(ROOT).with_name(file.stem + '_poses_only.npz')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(target, timestamps=d['timestamps'], poses_w2c=d['poses_w2c'])
            else:
                copy(file, expanded / file.relative_to(ROOT))
    for w in p['windows']:
        receipt = read(ROOT / 'cache' / w['window'] / 'RAW_RECEIPT.json')
        for row in receipt['frames']:
            for key in ['raw_path', 'path']:
                retain(row[key], 'Exact reused raw prediction or native-support injection retained locally.')
        for file in (ROOT / 'cache' / w['window']).rglob('*RECEIPT.json'):
            copy(file, expanded / file.relative_to(ROOT))
    for label in ['metricanything', 'native', 'native_day']:
        folder = pathlib.Path(p['sources'][label])
        for file in sorted(folder.rglob('*')):
            if not file.is_file() or '.git' in file.parts or '__pycache__' in file.parts:
                continue
            if file.suffix in {'.py', '.md', '.cu', '.cpp', '.h', '.cuh', '.yaml', '.yml', '.toml'} or file.name.lower().startswith(('license', 'copying')):
                copy(file, expanded / 'source_reference' / label / file.relative_to(folder))
    for label in ['evaluation', 'pose_math', 'runner_reference', 'old_inference', 'native_config']:
        file = pathlib.Path(p['sources'][label])
        copy(file, expanded / 'source_reference' / label / file.name)
    for w in p['windows']:
        copy(pathlib.Path(w['data']) / 'INPUT_MANIFEST.json', expanded / 'source_reference/data_identity' / w['window'] / 'INPUT_MANIFEST.json')
        copy(w['runtime'], expanded / 'source_reference/runtime' / w['environment'] / 'runtime_local.py')
    for old_name in ['GameCam-VO-METRICANYTHING-REPEAT-20261130', 'GameCam-VO-METRICANYTHING-REPEAT-20261130-R2']:
        old = ROOT.parent / old_name
        dest = expanded / 'engineering_interruptions' / old_name
        for name in ['PROTOCOL.json', 'INPUT_LOCK.json', 'EXECUTION_CODE_LOCK.json', 'ENGINEERING_REVISION.json',
                     'START.json', 'LAUNCH.json', 'OUTCOMES.json', 'SCHEDULE_STOPPED.json', 'RESOURCE_INTERRUPTION.json',
                     'RESOURCE_STOP_REVIEW.md', 'EXECUTION_STATUS.md', 'run_native.py', 'ba_observer.py',
                     'resource_guard.py', 'run_schedule_repeat.py']:
            if (old / name).exists():
                copy(old / name, dest / name)
        for folder in ['logs', 'resource_audit', 'outputs']:
            for file in sorted((old / folder).rglob('*')):
                if file.is_file() and file.suffix in {'.json', '.jsonl', '.log', '.md', '.py', '.yaml', '.npz'}:
                    copy(file, dest / file.relative_to(old))
    write(expanded / 'LOCAL_DENSE_EVIDENCE_MANIFEST.json', dict(files=list(retained.values()),
          note='Original RGB, GT camera files, weights, native extension binaries and environments are excluded. Dense predicted depth/map/U originals retained locally; original trajectories, online prefixes and pose-only derivatives are included.'))
    (expanded / 'REPRODUCE.md').write_text('# 复核入口\n\n'
        '先读FINAL_REVIEW.md和PROTOCOL.json。四个既有VIPER窗口，BASE/MA，seed44/45/46，共24条件；历史seed43不参与新增门槛。\n\n'
        'run_schedule_repeat.py先执行首组并暂停；resource_audit/check_first_cpu.py核验首组完整轨迹与资源。--continue-after-first继续23组。第一组保护器原件和代码锁保留，RESOURCE_WAIT_REVISION记录仅在后续启动前加入资源恢复等待。科学配置和协议一致。\n\n'
        '24条件全部封存后才运行score_repeat_cpu.py，再运行diagnose_cpu.py；resource_audit/review_all_cpu.py独立核验结果、门槛和源码锁继承链。resource_audit/report_repeat_cpu.py生成表与图。\n\n'
        '原始ZIP包含所有成功的最终64帧轨迹、真实在线输出、完整在线前缀、地图位姿、48份轨迹CSV（若24组全成功）、BA日志、资源采样、源码与两次旧资源中断。稠密原件保留本地并有哈希清单。\n\n'
        '不得删除one-shot标记覆盖重跑。复现需要新目录、既有只读模型/输入以及单独的CPU GT评分。缓存辅助耗时不代表端到端实时速度。没有新训练、接受/回退实现、新窗口阶段或远端研究任务。\n', encoding='utf-8')
    manifest = []
    for file in sorted(expanded.rglob('*')):
        if not file.is_file():
            continue
        relative = file.relative_to(expanded)
        if file.suffix.lower() in {'.jpg', '.jpeg', '.pth', '.pt', '.safetensors', '.so', '.exe', '.dll'}:
            raise RuntimeError('Excluded asset found in review')
        if file.suffix.lower() == '.png' and relative.parts[0] != 'figures':
            raise RuntimeError('Only generated scientific figure PNGs may be packaged')
        data = file.read_bytes()
        if file.suffix not in {'.npz', '.png', '.pdf'} and any(pattern.search(data) for pattern in helpers.SECRETS):
            raise RuntimeError('Secret pattern detected in review')
        manifest.append(dict(path=relative.as_posix(), bytes=len(data), sha256=sha(file)))
    save_table(expanded / 'SHA256_MANIFEST.csv', manifest)
    archive = delivery / NAME
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=3, allowZip64=True) as package:
        for file in sorted(expanded.rglob('*')):
            if file.is_file():
                package.write(file, file.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        for row in manifest:
            assert hashlib.sha256(package.read(row['path'])).hexdigest() == row['sha256']
    count = read(ROOT / 'SCHEDULE_COMPLETE.json')['completed'] * 2
    receipt = dict(status='SEALED', archive=str(archive), bytes=archive.stat().st_size, sha256=sha(archive),
                   manifest_files=len(manifest), archive_entries=len(manifest) + 1, crc_pass=True,
                   retained_dense_files=len(retained), original_trajectory_files=count,
                   readable_trajectory_csv_files=count, secret_matches=0,
                   raw_data_weights_env_binaries_excluded=True, scientific_remote_runs=0)
    write(delivery / 'PACKAGE_RECEIPT.json', receipt)
    (delivery / (NAME + '.sha256')).write_text(receipt['sha256'] + '  ' + NAME + '\n', encoding='ascii')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
