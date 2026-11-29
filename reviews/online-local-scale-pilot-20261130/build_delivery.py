"""Seal reports, runnable code, scores and auditable derived evidence."""
import csv
import hashlib
import importlib.util
import json
import pathlib
import shutil
import sys
import zipfile
from common import ROOT, localpath, plan, read, sha, verify_lock, write

NAME = 'GAMECAM_ONLINE_LOCAL_SCALE_PILOT_REVIEW_20261130.zip'


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main():
    if read(ROOT / 'results/SCORING_COMPLETE.json')['status'] != 'COMPLETE':
        raise RuntimeError('No complete sealed score')
    if read(ROOT / 'results/ZERO_CONTROL_SCORING_COMPLETE.json')['status'] != 'COMPLETE':
        raise RuntimeError('No complete identifiability-control score')
    verify_lock()
    code = read(ROOT / 'EXECUTION_CODE_LOCK.json')
    for row in code['files']:
        if sha(ROOT / row['path']) != row['sha256']:
            raise RuntimeError('Execution code changed after tracking')
    # Reuse the existing credential-pattern/archive checker without running its
    # former publication or experiment entry points.
    previous = ROOT.parent / 'GameCam-VO-U-LEAP-PILOT-20261130'
    sys.path.insert(0, str(previous))
    spec = importlib.util.spec_from_file_location('reused_delivery_checks', previous / 'build_delivery.py')
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    delivery = ROOT / 'deliveries'
    delivery.mkdir(exist_ok=True)
    expanded = delivery / 'expanded'
    expanded.mkdir(exist_ok=False)
    for source in sorted(ROOT.iterdir()):
        if source.is_file() and source.suffix in {'.py', '.json', '.md'}:
            copy(source, expanded / source.name)
    for part in ['results', 'logs']:
        for source in sorted((ROOT / part).rglob('*')):
            if source.is_file() and source.suffix in {'.csv', '.json', '.jsonl', '.log', '.md'}:
                copy(source, expanded / source.relative_to(ROOT))
    omitted = []

    def evidence(study_root, prefix):
        for run in sorted((study_root / 'outputs').iterdir()):
            if not run.is_dir():
                continue
            observations = sorted((run / 'observations').glob('*.npz'))
            selected = observations[len(observations) // 2] if observations else None
            for source in sorted(run.rglob('*')):
                if not source.is_file() or source.suffix not in {'.json', '.jsonl', '.yaml', '.npz'}:
                    continue
                relative = source.relative_to(study_root)
                if source.suffix == '.npz' and source.parent.name == 'observations' and source != selected:
                    omitted.append(dict(path=str(source), bytes=source.stat().st_size, sha256=sha(source),
                                        reason='Dense per-input observation tensors retained locally; scalar observations, all causal pose prefixes and one midpoint dense replay sample per run are in this review.'))
                else:
                    copy(source, expanded / prefix / relative)

    evidence(ROOT, pathlib.Path('.'))
    for suffix in ['', '-R2']:
        historical = ROOT.parent / ('GameCam-VO-ONLINE-LOCAL-SCALE-20261130' + suffix)
        prefix = pathlib.Path('historical_revisions') / historical.name
        for source in historical.iterdir():
            if source.is_file() and source.suffix in {'.py', '.json', '.md'}:
                copy(source, expanded / prefix / source.name)
        for source in (historical / 'logs').glob('*.log'):
            copy(source, expanded / prefix / 'logs' / source.name)
        evidence(historical, prefix)
    write(expanded / 'LOCAL_DENSE_EVIDENCE_MANIFEST.json', dict(files=omitted,
          note='These retained local derived tensors are not deleted and are not included in the review ZIP; hashes identify them. Raw RGB, GT files, model weights, raw feature/depth caches and environment binaries are excluded.'))
    protocol = plan()
    native = localpath(protocol['reuse']['native_source'])
    for source in sorted(native.rglob('*')):
        if source.is_file() and '.git' not in source.parts and '__pycache__' not in source.parts:
            if source.suffix in {'.py', '.cu', '.cpp', '.cuh', '.h', '.yaml', '.yml', '.md', '.toml'} or source.name.lower().startswith(('license', 'copying')):
                copy(source, expanded / 'source_reference/DROID-W' / source.relative_to(native))
    for name in ['scale_math', 'evaluation', 'native_config', 'hi_slam2']:
        source = localpath(protocol['reuse'][name])
        copy(source, expanded / 'source_reference' / name / source.name)
    for window in protocol['windows']:
        copy(localpath(window['runtime']), expanded / 'source_reference/runtime' / window['environment'] / 'runtime_local.py')
        copy(localpath(window['data']) / 'INPUT_MANIFEST.json', expanded / 'source_reference/data_identity' / window['window'] / 'INPUT_MANIFEST.json')
        copy(localpath(window['unidepth_cache']) / 'RECEIPT.json', expanded / 'source_reference/prior_receipts' / window['window'] / 'UNIDEPTH_RECEIPT.json')
        for kind in ['depth', 'features']:
            copy(localpath(window['common_cache']) / f'{kind}_RECEIPT_064.json',
                 expanded / 'source_reference/prior_receipts' / window['window'] / f'{kind}_RECEIPT_064.json')
    (expanded / 'REPRODUCE.md').write_text('''# 复核说明

先读 FINAL_REVIEW.md、PROTOCOL.json、revision_note.json，再核验 SHA256_MANIFEST.csv。

四种方案的在线已输出关键帧、所有前缀位姿、前端结束地图、Final BA 地图、完整64帧离线轨迹、逐BA调用及全部标量尺度观测随包提供。每组另提供一个中间事件的完整深度观测快照，可独立重算几何支持和尺度。其余逐事件稠密观测快照保留在原实验目录，LOCAL_DENSE_EVIDENCE_MANIFEST.json 记录原路径、大小和SHA256；它们未被删除，也不在本评审ZIP中。

原始RGB、逐像素/相机GT数据、模型权重、缓存、环境与CUDA二进制不分发。source_reference 提供实际复用源文件和资产收据。新运行必须重定位只读资产、另建输出和锁，不能删除原调度标记后冒充续跑。

GT仅用于 diagnose_cpu.py 与 score_cpu.py，在线主结果必须取 CAUSAL_EMITTED_COMMON_KF，不能用OFFLINE_FINAL64替代。共享尺度/时变尺度均在真实原生跟踪BA调用中接入，深度推理使用已缓存单图结果，端到端实时性未验证。
''', encoding='utf-8')
    files = sorted(path for path in expanded.rglob('*') if path.is_file())
    manifest = []
    for source in files:
        if source.suffix.lower() in {'.jpg', '.jpeg', '.png', '.pth', '.pt', '.safetensors', '.so', '.dll', '.exe'}:
            raise RuntimeError('Excluded asset in review')
        check.scan(source, source.read_bytes())
        manifest.append(dict(path=source.relative_to(expanded).as_posix(), bytes=source.stat().st_size, sha256=sha(source)))
    with (expanded / 'SHA256_MANIFEST.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['path', 'bytes', 'sha256'])
        writer.writeheader()
        writer.writerows(manifest)
    archive = delivery / NAME
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as package:
        for source in sorted(expanded.rglob('*')):
            if source.is_file():
                package.write(source, source.relative_to(expanded).as_posix())
    with zipfile.ZipFile(archive) as package:
        if package.testzip() is not None:
            raise RuntimeError('Archive CRC failed')
        for row in manifest:
            if hashlib.sha256(package.read(row['path'])).hexdigest() != row['sha256']:
                raise RuntimeError('Archive file mismatch')
    receipt = dict(status='SEALED', archive=str(archive), bytes=archive.stat().st_size, sha256=sha(archive),
                   crc_pass=True, manifest_files=len(manifest), archive_entries=len(manifest) + 1,
                   dense_observation_snapshots_retained_locally=len(omitted),
                   raw_data_weights_env_binaries_excluded=True, secret_pattern_matches=0,
                   research_remote_instance_connections=0)
    write(delivery / 'PACKAGE_RECEIPT.json', receipt)
    (delivery / (NAME + '.sha256')).write_text(receipt['sha256'] + '  ' + NAME + '\n', encoding='ascii')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
