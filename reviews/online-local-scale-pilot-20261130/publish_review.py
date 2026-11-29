"""Use the existing server-scoped publication API wrapper, without tokens.

Only GitHub API requests run through the credential wrapper. No experiment
process, GPU allocation, file staging or scientific parameter is changed there.
The original review ZIP is published byte-for-byte on a separate review branch.
"""
import base64
import hashlib
import json
import pathlib
import time
import zipfile
import requests
from common import ROOT, load_module, read, sha, write

REPO = 'Pseven0108/GameCam-VO'
BRANCH = 'codex/online-local-scale-pilot-20261130'
SLUG = 'online-local-scale-pilot-20261130'


def git_blob_sha(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def public_get(url, stream=False):
    for attempt in range(3):
        try:
            response = requests.get(url, headers={'User-Agent': 'GameCam-review-verifier'}, stream=stream, timeout=45)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 2:
                raise RuntimeError('Anonymous review verification request failed') from None
            time.sleep(1)


def main():
    publication = ROOT / 'publication'
    publication.mkdir(exist_ok=False)
    receipt = read(ROOT / 'deliveries/PACKAGE_RECEIPT.json')
    archive = pathlib.Path(receipt['archive'])
    if sha(archive) != receipt['sha256'] or archive.stat().st_size >= 95 * 1024**2:
        raise RuntimeError('Archive identity/size admission failed; preserve local review')
    source = ROOT.parent / 'GameCam-VO/operations/TASK011E_ARCHIVE_RECOVERY_R9_20261129/publish_recovery_review.py'
    transport = load_module('reused_scoped_review_transport', source)
    api_calls = [0]

    def api(method, path='', value=None):
        api_calls[0] += 1
        return transport.api(method, path, value)

    before = api('GET')
    if before['private']:
        raise RuntimeError('Unexpected private repository; no visibility changes')
    existing = requests.get('https://api.github.com/repos/' + REPO + '/git/ref/heads/' + BRANCH,
                            headers={'User-Agent': 'GameCam-review-verifier'}, timeout=30)
    if existing.status_code != 404:
        raise RuntimeError('Publication branch already exists or cannot establish absence')
    score = read(ROOT / 'results/SCORING_COMPLETE.json')
    print('PUBLISHING_ORIGINAL_ZIP', receipt['bytes'], flush=True)
    blob = api('POST', '/git/blobs', dict(content=base64.b64encode(archive.read_bytes()).decode('ascii'), encoding='base64'))
    archive_path = 'review-packages/' + archive.name
    expected = {archive_path: git_blob_sha(archive.read_bytes())}
    if blob['sha'] != expected[archive_path]:
        raise RuntimeError('Uploaded archive Git object mismatch')
    entries = [dict(path=archive_path, mode='100644', type='blob', sha=blob['sha'])]
    prefix = 'reviews/' + SLUG + '/'
    omitted = []
    for path in sorted((ROOT / 'deliveries/expanded').rglob('*')):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT / 'deliveries/expanded').as_posix()
        if path.suffix.lower() in {'.npz', '.npy', '.zip'}:
            omitted.append(dict(path=relative, bytes=path.stat().st_size, sha256=sha(path)))
            continue
        data = path.read_bytes()
        target = prefix + relative
        entries.append(dict(path=target, mode='100644', type='blob', content=data.decode('utf-8')))
        expected[target] = git_blob_sha(data)
    verdict = 'passed the exploratory gate' if score['temporal_scale_gate_passed'] else 'did not pass the exploratory gate'
    extras = {
        '.gitattributes': '* -text\n',
        'README.md': '# GameCam-VO online local-scale pilot\n\n'
            + f'[完整评审](reviews/{SLUG}/FINAL_REVIEW.md) · [完整原始ZIP](review-packages/{archive.name})\n\n'
            + f'2026-11-30. Four VIPER 64-frame windows, seed43. R3 completed16/16 core conditions and4 zero-scale controls; temporal scale {verdict}. Two earlier engineering interruptions retained.\n',
        prefix + 'PUBLICATION_NOTE.md': '# Publication note\n\n'
            + f'[完整原始 ZIP](../../review-packages/{archive.name})\n\nSHA-256: `{receipt["sha256"]}`\n\n'
            + '报告、代码、统计、原始标量观测与日志在Git树中展开。完整评审ZIP另包含派生位姿/地图和每组中间事件的稠密观测快照；EXPANDED_CONTENTS.json列出在ZIP中的派生二进制项。其他逐事件稠密观测保留本地，见LOCAL_DENSE_EVIDENCE_MANIFEST.json。原始RGB、GT文件、模型权重和环境不分发。发布只复用现有专用凭据包装器的GitHub API，不导出凭据，不操作实验进程或GPU。\n',
        prefix + 'EXPANDED_CONTENTS.json': json.dumps(dict(binary_files_in_original_zip=omitted,
            original_zip_sha256=receipt['sha256'], original_zip_path=archive_path), indent=2) + '\n',
        archive_path + '.sha256': receipt['sha256'] + '  ' + archive.name + '\n',
        'review-packages/PACKAGE_RECEIPT.json': json.dumps(receipt, indent=2) + '\n'
    }
    for path, content in extras.items():
        entries.append(dict(path=path, mode='100644', type='blob', content=content))
        expected[path] = git_blob_sha(content.encode('utf-8'))
    print('CREATING_REVIEW_TREE', len(entries), flush=True)
    tree = api('POST', '/git/trees', dict(tree=entries))
    commit = api('POST', '/git/commits', dict(message='Publish causal sliding-window scale pilot and complete review',
                                           tree=tree['sha'], parents=[]))['sha']
    write(publication / 'PREPARED_OBJECTS.json', dict(commit=commit, tree=tree['sha'], branch=BRANCH,
          zip_git_sha=blob['sha'], archive_sha256=receipt['sha256'], expected=expected))
    api('POST', '/git/refs', dict(ref='refs/heads/' + BRANCH, sha=commit))
    write(publication / 'PUSHED.json', dict(commit=commit, branch=BRANCH))
    remote_tree = public_get(f'https://api.github.com/repos/{REPO}/git/trees/{commit}?recursive=1').json()
    if remote_tree['truncated']:
        raise RuntimeError('Public tree truncated')
    actual = {row['path']: row['sha'] for row in remote_tree['tree'] if row['type'] == 'blob'}
    if actual != expected:
        raise RuntimeError('Expanded public files do not match sealed bytes')
    raw_root = f'https://raw.githubusercontent.com/{REPO}/{commit}/'
    report = public_get(raw_root + prefix + 'FINAL_REVIEW.md').content
    if hashlib.sha256(report).hexdigest() != sha(ROOT / 'FINAL_REVIEW.md'):
        raise RuntimeError('Public report mismatch')
    downloaded = publication / 'PUBLIC_VERIFY.zip'
    with public_get(raw_root + archive_path, stream=True) as response, downloaded.open('xb') as handle:
        for chunk in response.iter_content(2**20):
            handle.write(chunk)
    if sha(downloaded) != receipt['sha256']:
        raise RuntimeError('Public original ZIP hash mismatch')
    with zipfile.ZipFile(downloaded) as package:
        if package.testzip() is not None:
            raise RuntimeError('Public ZIP CRC failed')
    after = api('GET')
    if after['private'] != before['private'] or after['default_branch'] != before['default_branch']:
        raise RuntimeError('Repository metadata drift')
    result = dict(status='PUBLIC_VERIFIED', commit=commit, branch=BRANCH,
          report_url=f'https://github.com/{REPO}/blob/{commit}/{prefix}FINAL_REVIEW.md',
          expanded_url=f'https://github.com/{REPO}/tree/{commit}/{prefix}',
          zip_url=f'https://github.com/{REPO}/raw/{commit}/{archive_path}',
          public_tree_files_matched=len(expected), zip_sha256=receipt['sha256'], public_zip_crc_pass=True,
          visibility_unchanged=True, default_branch_unchanged=True, credential_exported=False,
          publication_scoped_api_calls=api_calls[0], scientific_remote_runs=0,
          local_delivered_zip_copies_removed=False)
    write(publication / 'PUBLIC_VERIFICATION.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
