"""Disclose recovery attempts and resource-policy differences alongside all scores."""
import csv
import datetime
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
TASK=ROOT/"candidate"


def write_csv(path,rows):
    with path.open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader();w.writerows(rows)


def main():
    end=json.loads((HERE/"reports/FINAL_SCHEDULE_COMPLETE.json").read_text(encoding="utf-8"))
    results=json.loads((HERE/"evaluation/full/RESULTS.json").read_text(encoding="utf-8"))
    validation=json.loads((HERE/"reports/INDEPENDENT_VALIDATION.json").read_text(encoding="utf-8"))
    assert end["successes"]==12 and end["lifetime_attempts"]==15 and validation["metric_checks"]==84
    rows=[]
    for run in sorted((TASK/"outputs").iterdir()):
        if not run.is_dir():continue
        attempt=json.loads((run/"ATTEMPT.json").read_text(encoding="utf-8"))
        complete=(run/"COMPLETE.json").exists()
        witness=HERE/"diagnostics"/run.name/"OBSERVER_RECEIPT.json"
        observed=json.loads(witness.read_text(encoding="utf-8")) if witness.exists() else None
        policy=observed["allocator"] if observed else "expandable_segments:True (sealed launcher)"
        rows.append(dict(run_id=run.name,arm=attempt["arm"],seed=attempt["seed"],status="COMPLETE" if complete else "FAILED_PRESERVED",
                         frames_scored=64 if complete else 0,used_in_accuracy_analysis=complete,
                         allocator=policy,cache_fraction=.8 if "garbage_collection_threshold" in policy else "default",
                         original_completed_reused=attempt["seed"]==43,
                         failure_diagnosis=("" if complete else ("WSL residency OOM under ordinary cache" if run.name.startswith("SPLAT") else "WSL VMM mapping error; initial uninstrumented incident is inferred"))))
    assert len(rows)==15 and sum(r["used_in_accuracy_analysis"] for r in rows)==12
    write_csv(HERE/"evaluation/ALL_ATTEMPT_ACCOUNTING.csv",rows)
    accounting=dict(status="COMPLETE_WITH_RESOURCE_POLICY_DEVIATIONS",complete_conditions=12,
                    planned_conditions=12,lifetime_attempts=15,preserved_failures=3,previous_successes_reused=4,
                    new_successes=8,remaining_unstarted=0,automatic_retries=0,
                    full_regression_tests=64,additional_storage_contract_tests=8,independent_metric_checks=84,
                    protected_assets_unchanged=validation["protected_unchanged"],new_server_connections=0,
                    completed_unbounded_run_with_kernel_warning=1,final_bounded_runs_with_no_new_residency_errors=7,
                    strict_uniform_runtime_repeatability="NOT_CERTIFIED",
                    numerical_screen_passes=[x["candidate"] for x in results["paired"] if x["stage1_gate"]],
                    algorithm_parameters_modified=False,source_modified=False,extension_recompiled=False,
                    original_r2_or_production_modified=False,new_phase_started=False)
    with (HERE/"reports/FINAL_DECISION.json").open("x",encoding="utf-8") as f:json.dump(accounting,f,ensure_ascii=False,indent=2)
    base=(HERE/"FAILURE_CAUSE_REPORT.md").read_text(encoding="utf-8")
    additions="""# 最终故障结论与缓存修复补充

**故障已定位到 WSL GPU 显存驻留／分配路径；本轮通过有界普通缓存管理完成余下实验。厂商驱动/内核内部的根本缺陷未获得证明。**

## 为什么关闭 expandable 还不够

`A5_HI_GRID_JDSA_seed44_003` 在普通分配器下完成，但它的dmesg仍新增过一次驻留ENOMEM；不能把该次成功解释为无资源异常。随后 `SPLAT_JDSA_seed44_001` 在普通分配器下发生新的 CUDA out-of-memory，失败时新增同一类 `dxgkio_make_resident: Ioctl failed: -12`。该次PyTorch已分配峰值约4662MiB、缓存峰值7280MiB，说明仅关闭VMM路径并未消除整体驻留压力。

因此最终使用以下**进程级存储管理设置**，不改张量数值、精度、形状、模型、图结构或BA公式：

```
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False,garbage_collection_threshold:0.7,max_split_size_mb:128
torch.cuda.set_per_process_memory_fraction(0.80)
```

合成拼接验证通过，缓存峰值6,486,491,136 bytes；随后7项有界缓存完整运行的前后dmesg逐一核对，新增驻留ENOMEM为0。每项均保持原始64帧、640×360、buffer96、stride1与原生后处理。真实结果见逐项COMPLETE及OBSERVER收据。

0.80是本地进程缓存安全上限，不是深度先验权重。0.7和128是闲置缓存回收/分割规则，不是算法超参数。它们不会将数据迁移到新数据集，不会修改GPU驱动，也没有替换任何CUDA扩展。

## 完整失败账本

| 尝试 | 结果 | 证据 |
| --- | --- | --- |
| A5_HI_GRID_JDSA_seed44_001 | 原历史device not ready | 未改写的原日志；没有C++或失败时dmesg |
| A5_HI_GRID_JDSA_seed44_002 | 原设置下复现；setAccess/WSL驻留ENOMEM | 完整C++、dmesg、内存快照 |
| SPLAT_JDSA_seed44_001 | 普通缓存仍触发驻留OOM | 完整C++、dmesg、内存快照 |

三次失败都不产生可评分轨迹，不计算ATE，不用插值补齐，不从总尝试次数中删除。恢复尝试使用新ID，成功结果从不重算。每个调度阶段均在首错停止；只有完成取证与独立缓存修复后，才根据用户本轮明确的诊断并继续授权启动新的恢复阶段。

## 资源策略差异与解释

| 区组/条件 | 实际显存策略 |
| --- | --- |
| Seed43四组 | 原expandable缓存，成功结果原样复用 |
| Seed44 A5＋网格 | 普通缓存，尚未加有界回收 |
| Seed44其余三组 | 有界普通缓存 |
| Seed45四组 | 有界普通缓存 |

所以不能宣称所有三个种子使用完全相同的运行环境，Seed44区组内部也有缓存策略差异。下面的轨迹数字均有效，但精度的重复性筛选需连同这项限制阅读。若以后要求严格统一运行环境，应另行冻结统一资源策略设计新验证，不能擅自重跑并替换本轮结果。

以下保留首次诊断报告，作为查证过程记录；其中“关闭expandable后一次成功”仅是阶段观察，不等于最终充分修复。

---

"""
    with (HERE/"FAILURE_CAUSE_FINAL.md").open("x",encoding="utf-8") as f:f.write(additions+base)
    report=(HERE/"FINAL_REVIEW.md").read_text(encoding="utf-8")
    heading="""# 本地深度先验重复实验：故障诊断与恢复最终评审

2026-11-29，Asia/Shanghai。

**12/12条件完整完成：保留已有4次成功，补齐8个条件。总计15次尝试，3次失败现场完整保留，0个未启动条件。**

工程恢复完成，原始算法参数、冻结源码、扩展、权重和输入未改变。通过真实复现定位WSL显存映射/驻留问题，并以进程级缓存控制绕行；没有修改驱动、重启机器、连接服务器或改变远端实验。

**研究解释限制：三种子包含显存分配策略差异，Seed44区组内部也不完全一致。表中数值和配对统计是如实的本地开发窗口观察，不构成统一运行环境的严格重复性证书。**

[失败原因与修复完整证据](FAILURE_CAUSE_FINAL.md) · [全部15次尝试账本](evaluation/ALL_ATTEMPT_ACCOUNTING.csv) · [最终状态](reports/FINAL_DECISION.json)

以下原预注册筛选门槛按实际数据计算，没有根据成绩调参。其PASS只表示这套数值门槛满足，需附带上述资源策略差异，不能直接晋升Baseline。

---

"""
    # Preserve the evaluator's original table/figures and all numerical results.
    report=heading+report
    report+="\n\n## 独立核验与封存\n\n64项完整CPU回归、8项追加缓存续跑合同检查、84项独立ATE/路径/RPE复算通过。1245个历史保护文件大小和SHA256未变。所有算法模块与原生扩展均未修改或重编译。\n\n"
    report+="全套原始轨迹、15次尝试日志、逐次BA收据、NPZ辅助更新、种子、配置、失败allocator快照及源代码随完整ZIP提供。图中的误差均为VIPER游戏坐标单位，不声称物理米制精度。没有自动进入新窗口、固定状态重放或远端实验。\n"
    report+="\n两个候选是论文机制的局部迁移版本，不是完整DROID-Splat或HI-SLAM2系统复现。尺度/偏移或尺度网格在独立辅助步骤中调整先验，再进入冻结原生BA；具体数学和阶段隔离见随包源码与BA日志。\n"
    (HERE/"FINAL_REVIEW.md").write_text(report,encoding="utf-8")
    print(json.dumps(accounting,ensure_ascii=False,indent=2))


if __name__=="__main__":main()
