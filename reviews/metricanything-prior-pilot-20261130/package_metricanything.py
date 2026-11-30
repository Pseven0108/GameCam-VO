"""Package complete trajectory evidence and readable review using existing helpers."""
import hashlib
import pathlib
import shutil
import zipfile
import numpy as np
from common import ROOT, read, write, sha, plan, verify_lock, save_table, load

NAME = 'GAMECAM_METRICANYTHING_PRIOR_PILOT_REVIEW_20261130.zip'


def main():
    assert read(ROOT/'results/SCORING_COMPLETE.json')['status'] == 'COMPLETE'
    assert read(ROOT/'results/PRIOR_AUDIT_COMPLETE.json')['status'] == 'PASS'
    assert read(ROOT/'results/INDEPENDENT_REVIEW_CHECK.json')['status'] == 'PASS'
    verify_lock()
    for row in read(ROOT/'EXECUTION_CODE_LOCK.json')['files']:
        assert sha(ROOT/row['path']) == row['sha256']
    helpers = load('existing_review_packaging_helpers', ROOT/'build_delivery.py')
    copy = helpers.copy; secrets = helpers.SECRETS
    p = plan(); delivery = ROOT/'deliveries'; delivery.mkdir(exist_ok=True)
    expanded = delivery/'expanded'; expanded.mkdir(exist_ok=False)
    legacy = {'build_delivery.py', 'build_report.py', 'finalize_evidence_cpu.py', 'publish_review.py', 'run_schedule.py', 'setup_study.py'}
    for file in sorted(ROOT.iterdir()):
        if file.is_file() and file.suffix in {'.py', '.json', '.md'}:
            target = expanded/('reference_unexecuted' if file.name in legacy else '')/file.name
            copy(file, target)
    for folder in ['results', 'logs', 'trajectory_exports', 'engineering_r1']:
        for file in sorted((ROOT/folder).rglob('*')):
            if file.is_file() and file.suffix in {'.csv', '.json', '.log', '.jsonl', '.md', '.yaml', '.py'}:
                copy(file, expanded/file.relative_to(ROOT))
    old = pathlib.Path(p['engineering_revision']['parent'])
    for name in ['run_native.py', 'run_schedule.py', 'audit_priors_cpu.py', 'predict_metricanything.py', 'setup_study.py']:
        copy(old/name, expanded/'engineering_r1/original_sources'/name)
    retained = {}

    def retain(path, reason):
        path = pathlib.Path(path)
        retained[str(path)] = dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path), reason=reason)

    for run in sorted((ROOT/'outputs').iterdir()):
        if not run.is_dir(): continue
        for file in sorted(run.rglob('*')):
            if not file.is_file() or file.suffix not in {'.json', '.jsonl', '.npz', '.yaml'}: continue
            if file.name in {'keyframe_state.npz', 'frontend_state.npz'}:
                retain(file, 'Complete dense map/U state retained locally; all corresponding poses provided.')
                with np.load(file, allow_pickle=False) as values:
                    target = expanded/file.relative_to(ROOT).with_name(file.stem+'_poses_only.npz')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(target, timestamps=values['timestamps'], poses_w2c=values['poses_w2c'])
            else:
                copy(file, expanded/file.relative_to(ROOT))
    for w in p['windows']:
        receipt = read(ROOT/'cache'/w['window']/'RAW_RECEIPT.json')
        for row in receipt['frames']:
            for key in ['raw_path', 'path']:
                retain(row[key], 'Raw MetricAnything prediction or exact native-support injection retained locally.')
        for file in (ROOT/'cache'/w['window']).rglob('*RECEIPT.json'):
            copy(file, expanded/file.relative_to(ROOT))
    write(expanded/'LOCAL_DENSE_EVIDENCE_MANIFEST.json', dict(files=list(retained.values()),
        note='Dense originals remain at the listed local paths. RGB, evaluation GT camera files, checkpoints, environments and native binaries excluded.'))
    for label in ['metricanything', 'native', 'native_day']:
        folder = pathlib.Path(p['sources'][label])
        for file in sorted(folder.rglob('*')):
            if not file.is_file() or '.git' in file.parts or '__pycache__' in file.parts: continue
            if file.suffix in {'.py', '.md', '.cu', '.cpp', '.h', '.cuh', '.yaml', '.yml', '.toml'} or file.name.lower().startswith(('license', 'copying')):
                copy(file, expanded/'source_reference'/label/file.relative_to(folder))
    for label in ['evaluation', 'pose_math', 'runner_reference', 'old_inference', 'native_config']:
        file = pathlib.Path(p['sources'][label]); copy(file, expanded/'source_reference'/label/file.name)
    for w in p['windows']:
        copy(pathlib.Path(w['data'])/'INPUT_MANIFEST.json', expanded/'source_reference/data_identity'/w['window']/'INPUT_MANIFEST.json')
        copy(w['runtime'], expanded/'source_reference/runtime'/w['environment']/'runtime_local.py')
    (expanded/'REPRODUCE.md').write_text(
        '# 复核入口\n\n先读FINAL_REVIEW.md、PROTOCOL.json和ENGINEERING_REVISION.json。\n\n'
        '正式统计8个实验条件：四窗口×BASE/MA×seed43。R1 Day BASE完整封存后原样复用，R2七组完成；R1另有一次在跟踪前触发的缓存登记表KeyError，日志与原代码保留。\n\n'
        '运行入口run_remaining_r2.py；官方推理薄适配predict_metricanything.py；评分score_cpu.py；报告与16份CSV导出report_metricanything.py。reference_unexecuted保存继承而未执行的旧模板，不能把其中MoGe描述当作本轮方法。\n\n'
        '原始ZIP包含8份64帧最终轨迹、8份真实在线输出、完整在线前缀、各地图全部位姿、16份CSV、逐次BA日志及数据审计。完整稠密地图/U与深度原件保留本地，详见LOCAL_DENSE_EVIDENCE_MANIFEST.json。\n\n'
        'GT仅在轨迹全部封存后的CPU评分读取；无GT文件分发。Sim3、SE3与原始RPE分开解释。不得删除one-shot标记覆盖重跑；复现应采用新目录与新锁。\n\n'
        '本地单种子64帧窗口开发结果；缓存辅助运行速度不是端到端实时指标。远端A5科研任务未接入本轮流程。\n', encoding='utf-8')
    rows = []
    for file in sorted(expanded.rglob('*')):
        if not file.is_file(): continue
        if file.suffix.lower() in {'.jpg', '.png', '.jpeg', '.pth', '.pt', '.safetensors', '.so', '.exe', '.dll'}:
            raise RuntimeError('Excluded asset found in review')
        data = file.read_bytes()
        if file.suffix != '.npz' and any(pattern.search(data) for pattern in secrets):
            raise RuntimeError('Secret pattern detected in review')
        rows.append(dict(path=file.relative_to(expanded).as_posix(), bytes=len(data), sha256=sha(file)))
    save_table(expanded/'SHA256_MANIFEST.csv', rows)
    archive = delivery/NAME
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=3, allowZip64=True) as package:
        for file in sorted(expanded.rglob('*')):
            if file.is_file(): package.write(file, file.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as package:
        if package.testzip() is not None: raise RuntimeError('ZIP CRC failed')
        for row in rows:
            if hashlib.sha256(package.read(row['path'])).hexdigest() != row['sha256']:
                raise RuntimeError('ZIP internal SHA mismatch')
    receipt = dict(status='SEALED', archive=str(archive), bytes=archive.stat().st_size, sha256=sha(archive),
        manifest_files=len(rows), archive_entries=len(rows)+1, crc_pass=True, retained_dense_files=len(retained),
        original_trajectory_files=16, readable_trajectory_csv_files=16, secret_matches=0,
        raw_data_weights_env_binaries_excluded=True, scientific_remote_runs=0)
    write(delivery/'PACKAGE_RECEIPT.json', receipt)
    (delivery/(NAME+'.sha256')).write_text(receipt['sha256']+'  '+NAME+'\n', encoding='ascii')
    print(receipt, flush=True)


if __name__ == '__main__':
    main()
