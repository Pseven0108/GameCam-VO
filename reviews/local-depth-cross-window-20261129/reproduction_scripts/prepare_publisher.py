"""Reuse the verified delivery workflow, changing only new-stage paths and scope."""
from pathlib import Path

ROOT=Path(__file__).resolve().parent
old=ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129/resume_20261129_01/publish_final.py"
text=old.read_text(encoding="utf-8")
edits=[
    ('ROOT=HERE.parent','ROOT=HERE'),
    ('SLUG="local-depth-candidate-recovery-20261129"','SLUG="local-depth-cross-window-20261129"'),
    ('GAMECAM_LOCAL_DEPTH_CANDIDATE_RECOVERY_REVIEW.zip','GAMECAM_LOCAL_DEPTH_CROSS_WINDOW_REVIEW.zip'),
    ('assert sha(ARCHIVE)==v["sha256"] and v["complete_conditions"]==12 and v["preserved_failed"]==3','assert sha(ARCHIVE)==v["sha256"] and v["planned"]==36'),
    ('str(ROOT/"publication/repo")','str(ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129/resume_20261129_01/publication/repo")'),
    ('"1074d39b01fa7b50b855b5c3bb353217b4d20c44"','"f2c36297b0d4ebf26264014cc8f2221a486d5cb3"'),
    ('历史 review/Release','历史 review/Release'),
    ('entry+=','entry+='),
    ('## 2026-11-29：深度先验重复实验故障诊断与恢复','## 2026-11-29：冻结深度先验候选三环境新窗口验证'),
    ('保留之前4条成功轨迹，补齐8个条件：12/12条件完成，15次总尝试，3次失败现场保留。WSL显存映射/驻留问题通过进程级缓存管理绕行。算法参数未变；资源策略差异如实列出，不能据此宣称统一运行环境的严格重复性。',
     'Night/Rain/Snow三个Train新窗口，四方案×三种子，36个计划条件；同一有界显存策略。按环境报告全部成功/失败与配对结果，不称最终盲测，不自动晋升Baseline。'),
    ('Diagnose WSL CUDA residency failure and complete depth-prior seed blocks','Validate frozen depth-prior candidates on three new VIPER windows'),
    ('        cause_report=f"https://github.com/{REMOTE}/blob/{commit}/reviews/{SLUG}/FAILURE_CAUSE_FINAL.md",archive_url=asset))','        archive_url=asset))'),
    ('name="Depth-prior repeats recovered: 12 complete, WSL residency diagnosis"','name="Depth-prior candidates: three new VIPER windows, uniform runtime"'),
    ('body=f"[Final review]({r[\'final_report\']})\\n\\n[Failure diagnosis]({r[\'cause_report\']})\\n\\n"','body=f"[Final review]({r[\'final_report\']})\\n\\n"'),
    ('"12/12 arm-seed conditions complete;15 lifetime attempts,3 preserved failures.4 prior successful runs preserved and8 conditions completed after user-authorized recovery. "',
     '"36 pre-registered conditions: three new Train windows x four frozen arms x seeds43/44/45. All planned success/failure outcomes are retained. "'),
    ('"One64-frame VIPER Train Day004 development window. Algorithm/inputs/extensions unchanged; process allocator changes disclosed. "',
     '"Night010, Rain031, Snow034; each64 frames at640x360/stride1/buffer96. Uniform bounded native allocator; no model or algorithm tuning. "'),
    ('"All trajectories, derived arrays, allocator metadata, raw logs, source, tests and SHA manifest in the full original ZIP. No remote experiment access. "',
     '"All produced trajectories, derived arrays, raw logs, source, tests and SHA manifest in the full original ZIP. New to these candidates, not a fully blind test. No remote experiment access. "'),
]
for a,b in edits:
    if a==b:continue
    if a not in text:raise RuntimeError("Publisher adaptation anchor missing: "+a[:120])
    text=text.replace(a,b)
with (ROOT/"publish_review.py").open("x",encoding="utf-8") as f:f.write(text)
print("NEW_STAGE_PUBLISHER_READY")
