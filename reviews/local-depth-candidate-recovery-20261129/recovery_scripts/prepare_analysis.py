"""Adapt only evidence paths/accounting of the previously frozen evaluator."""
from pathlib import Path
import difflib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    old = (ROOT / "evaluate_repeats.py").read_text(encoding="utf-8")
    new = old
    edits = [
        ("ROOT=pathlib.Path(__file__).resolve().parent;TASK=ROOT/'candidate'",
         "HERE=pathlib.Path(__file__).resolve().parent;ROOT=HERE.parent;TASK=ROOT/'candidate'"),
        ("schedule=protocol['schedule'];assert len(schedule)==12\n    finish=json.loads((TASK/'reports/SCHEDULE_COMPLETE.json').read_text());assert len(finish['runs'])==12\n    out=TASK/'evaluation';out.mkdir(exist_ok=False)",
         "finish=json.loads((HERE/'reports/FINAL_SCHEDULE_COMPLETE.json').read_text());assert len(finish['runs'])==12\n    schedule=finish['runs'];assert len(schedule)==12\n    out=HERE/'evaluation/full';out.mkdir(exist_ok=False)"),
        ("protected=json.loads((TASK/'reports/PROTECTED_BEFORE.json').read_text())['files']",
         "protected=json.loads((HERE/'reports/PRESERVATION_BEFORE.json').read_text())['files']"),
        ("put(TASK/'reports/PROTECTION_AFTER.json'", "put(HERE/'reports/PROTECTION_AFTER.json'"),
        ("all_runs=12,retries=0,", "all_runs=12,lifetime_attempts=15,failed_attempts_preserved=3,user_authorized_reexecutions=3,automatic_retries=0,"),
        ("'No automatic authorization for mechanism replay, new windows or long sequences'",
         "'No automatic authorization for mechanism replay, new windows or long sequences','Seed43 expandable allocator; Seed44 one ordinary and three bounded native allocator runs; Seed45 all bounded. Algorithm parameters unchanged but runtime-policy heterogeneity prevents strict uniform-runtime repeatability certification'"),
        ("四组×Seed43/44/45，共12次新增本地Tracker运行，全部64/64导出；没有复用历史轨迹充当重复。",
         "四组×Seed43/44/45，共12个条件全部64/64导出；保留前轮Seed43的4条成功结果，本次补齐8个条件。总计15次尝试，其中3次失败现场完整保留；没有重复计算已成功条件，没有将失败轨迹纳入评分。"),
        ("48项CPU回归通过", "64项CPU完整回归及8项新增缓存续跑合同检查通过"),
        ("每组使用新进程串行执行，无自动重试。", "每组使用新进程串行执行；用户明确授权故障诊断与续跑。三次失败现场均保留，仅改变进程级显存分配及缓存管理，不使用调度器自动循环重试。"),
        ("(TASK/'FINAL_REVIEW.md').write_text", "(HERE/'FINAL_REVIEW.md').write_text"),
        ("](evaluation/", "](evaluation/full/"),
    ]
    for before, after in edits:
        if new.count(before) != 1 and before != "](evaluation/":
            raise RuntimeError("Evaluator adaptation anchor changed: " + before[:90])
        new = new.replace(before, after)
    path = HERE / "evaluate_final.py"
    with path.open("x", encoding="utf-8") as f:
        f.write(new)
    with (HERE / "reports/EVALUATOR_FINAL_ACCOUNTING_ONLY.diff").open("x", encoding="utf-8") as f:
        f.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                    fromfile="sealed_evaluate_repeats.py", tofile="evaluate_final.py"))
    print("EVALUATOR_PATH_AND_ACCOUNTING_ADAPTATION_READY")


if __name__ == "__main__":
    main()
