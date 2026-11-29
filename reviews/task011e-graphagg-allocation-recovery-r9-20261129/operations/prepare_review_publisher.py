"""Derive an independent R9 publisher from the already verified R6 delivery flow."""
from pathlib import Path

BASE=Path(__file__).resolve().parent


def main():
    old=BASE.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129/publish_recovery_review.py'
    src=old.read_text(encoding='utf-8')
    replacement="import sys\nsys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'TASK011E_ARCHIVE_RECOVERY_R6_20261129'))\nfrom transport import atomic,remote,sha\nBASE=pathlib.Path(__file__).resolve().parent"
    assert src.count('from transport import BASE,atomic,remote,sha')==1
    src=src.replace('from transport import BASE,atomic,remote,sha',replacement)
    src=src.replace("NAME='task011e-archive-recovery-r6-20261129'","NAME='task011e-graphagg-allocation-recovery-r9-20261129'")
    src=src.replace("ZIP='GAMECAM_TASK011E_ARCHIVE_RECOVERY_R6_REVIEW.zip'","ZIP='GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip'")
    src=src.replace("BRANCH='codex/task011e-archive-recovery-r6-20261129'","BRANCH='codex/task011e-graphagg-recovery-r9-20261129'")
    start=src.index("    (PUB/'README.md').write_text(")
    end=src.index('    patterns=',start)
    docs='''    (PUB/'README.md').write_text('''+repr('''# GameCam-VO TASK011E R9 engineering recovery

2026-11-29. The original 79 successful jobs are preserved and reused.
R9 resumes order80 with an explicit-output-size adapter to the installed
scatter_mean. The previously failing GraphAgg call60 has passed.
The 285-condition study remains RUNNING_NOT_FINAL.

- [完整中文工程评审](reviews/task011e-graphagg-allocation-recovery-r9-20261129/FINAL_REVIEW.md)
- [全部展开证据](reviews/task011e-graphagg-allocation-recovery-r9-20261129/)
- [完整评审ZIP](review-packages/GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip)
- [ZIP SHA-256](review-packages/GAMECAM_TASK011E_GRAPHAGG_RECOVERY_R9_REVIEW.zip.sha256)

96/96 Linux CPU tests and 12/12 deployed GPU synthetic-feature pairs passed.
These checks do not prove full-network/trajectory bitwise equivalence.
The underlying cause of the original invalid allocation is not established.
Frozen BA, source, extension, weights, data, arms, seeds, input sizes, order,
and the10GiB disk safety floor remain unchanged. No shutdown is authorized.
This isolated review branch preserves the public visibility and default branch.
Raw data, model weights, tensor blocks and credentials are excluded.
''')+''',encoding='utf-8')
    (PUB/'REVIEW_INDEX.md').write_text('''+repr('# 工程评审索引\n\n[Task011E R9 GraphAgg恢复与独立续跑](reviews/task011e-graphagg-allocation-recovery-r9-20261129/FINAL_REVIEW.md)。\n\n状态RUNNING_NOT_FINAL。原79项成功结果未重算。不是285项最终评审。\n')+''',encoding='utf-8')
    (PUB/'PROJECT_STATUS.md').write_text('''+repr('# 本次工程状态\n\nTASK011E_R9_RUNNING_NOT_FINAL。原故障GraphAgg call60已通过，独立Attempt继续原串行任务；完整轨迹与科学结果以最终终态为准。服务器保持开机。\n')+''',encoding='utf-8')
'''
    src=src[:start]+docs+src[end:]
    src=src.replace('TASK011E R6: preserve50 successes, repair archive backpressure and resume isolated attempt',
                    'TASK011E R9: preserve79 successes, bound scatter output allocation and resume isolated attempt')
    src=src.replace('gamecam-task011e-r5-publication-','gamecam-task011e-r9-publication-')
    compile(src,str(BASE/'publish_recovery_review.py'),'exec')
    out=BASE/'publish_recovery_review.py'
    with out.open('x',encoding='utf-8') as f:f.write(src)
    print('Prepared independent R9 publisher; no publication or research operation executed')


if __name__=='__main__':main()
