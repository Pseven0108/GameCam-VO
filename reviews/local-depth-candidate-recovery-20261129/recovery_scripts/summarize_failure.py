"""Separate observed failure facts, source inference, and vendor uncertainty."""
import csv
import datetime
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def main():
    witness=HERE/"diagnostics/A5_HI_GRID_JDSA_seed44_002"
    error=json.loads((witness/"OBSERVER_RECEIPT.json").read_text(encoding="utf-8"))
    dmesg=(witness/"DMESG_AFTER.txt").read_text(encoding="utf-8")
    before=(witness/"DMESG_BEFORE.txt").read_text(encoding="utf-8")
    events=[s for s in dmesg.splitlines() if "dxgkio_make_resident: Ioctl failed: -12" in s]
    assert events and not any(s in before for s in events)
    assert "ExpandableSegment" in error["error"] and "setAccess" in error["error"]
    fixed=ROOT/"candidate/outputs/A5_HI_GRID_JDSA_seed44_003/COMPLETE.json"
    success=json.loads(fixed.read_text(encoding="utf-8"))
    assert success["status"]=="COMPLETE" and success["frames"]==64
    observations=[
        dict(level="DIRECT",finding="Original allocator reproduced failure at input index29 / RGB1687 in CorrBlock.cat",evidence="diagnostics/A5_HI_GRID_JDSA_seed44_002/TRACEBACK.txt"),
        dict(level="DIRECT",finding="C++ failure originates in expandable-segment mapAndSetAccess/setAccess during allocation, before the cat compute kernel",evidence="diagnostics/A5_HI_GRID_JDSA_seed44_002/OBSERVER_RECEIPT.json"),
        dict(level="DIRECT",finding="Failure-time WSL dxgkio_make_resident returned -12 / ENOMEM",evidence="diagnostics/A5_HI_GRID_JDSA_seed44_002/DMESG_AFTER.txt"),
        dict(level="DIRECT",finding="PyTorch reports zero CUDA OOM exceptions despite the lower-level residency failure",evidence="diagnostics/A5_HI_GRID_JDSA_seed44_002/MEMORY_SUMMARY.txt"),
        dict(level="DIRECT",finding="Switching only per-process expandable_segments to False permits the same arm/seed/input to finish all64 frames",evidence="candidate/outputs/A5_HI_GRID_JDSA_seed44_003/COMPLETE.json"),
        dict(level="INFERRED",finding="The initial uninstrumented _001 incident likely shares the captured VMM/residency failure mechanism",evidence="candidate/reports/RUN_A5_HI_GRID_JDSA_seed44_001.log"),
        dict(level="UNRESOLVED",finding="The exact vendor-level reason for WSL residency rejection (physical budget, eviction, or driver/kernel defect) is not established",evidence="No driver or kernel changes and no vendor debugging performed"),
    ]
    receipt=dict(created=datetime.datetime.now().astimezone().isoformat(),failure_layer="WSL_CUDA_VMM_RESIDENCY_MAPPING",
                 native_allocator_call="cuMemSetAccess",kernel_error="dxgkio_make_resident -12 (ENOMEM)",
                 ordinary_torch_oom_observed=False,candidate_ba_formula_error_established=False,
                 original_uninstrumented_incident_same_cause="INFERRED_FROM_SAME_POINT_AND_REPRODUCTION",
                 mitigation="Per-process expandable_segments:False",mitigation_first_full64_pass=True,
                 vendor_level_root_cause="NOT_ESTABLISHED",facts=observations)
    with (HERE/"reports/FAILURE_DIAGNOSIS.json").open("x",encoding="utf-8") as f:
        json.dump(receipt,f,ensure_ascii=False,indent=2)
    with (HERE/"reports/FAILURE_EVIDENCE.csv").open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["level","finding","evidence"]);w.writeheader();w.writerows(observations)
    text="""# 本地 CUDA 失败原因与恢复措施

本轮确认的故障层是 **WSL CUDA 显存驻留／虚拟地址映射路径**。不能将这次失败解释为深度先验候选的 BA 数学错误。

## 直接证据

1. 未改变原设置的 `_002` 诊断尝试，在与历史 `_001` 相同的输入 index29（RGB1687）重现 `device not ready`。该 MotionFilter 收据不代表该帧前端优化已经完成。
2. 新增 C++ 堆栈定位到 `ExpandableSegment::mapAndSetAccess` / `setAccess`。此时 `torch.cat` 正在申请结果张量的存储；尚未进入该次拼接的计算 kernel。
3. 同一次运行新增 `dxgkio_make_resident: Ioctl failed: -12`，即底层驻留请求返回 ENOMEM。PyTorch 的普通 CUDA OOM 计数仍为零。因此不能把“没有 torch OOM 文本”解释为“故障与显存管理无关”。
4. 改为进程级 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False` 后，同一 arm、同一 Seed44、同一输入在 `_003` 完整成功64帧。没有修改驱动、WSL配置、PyTorch版本、BA扩展、模型、精度、分辨率或算法参数。

## 修复范围

仅更换本轮子进程的显存分配路径，避开可扩展分段使用的 VMM 映射调用。原冻结 launcher 和 PROTOCOL 文件不改，修复命令及调度放在独立恢复目录。两次失败均保留，不以失败的部分轨迹计算精度，不覆盖已完成Seed43。

基础合成拼接在 True 与 False 下都通过；合成测试未能单独复现真实模型调度中的驻留失败。这正是进一步用真实失败条件取证的必要性，不能只凭合成 PASS 宣称问题已修复。

## 仍未证明的内容

- 驻留失败的最底层原因究竟是 WDDM/WSL 的预算与驱逐行为，还是驱动或内核实现问题，尚未获得厂商级证明。
- 历史 `_001` 没有 C++ 和失败时 dmesg；将其归入相同机制是同位置复现支持的推断，直接证据来自 `_002`。
- WSL启动时的 field-spanning-write 警告也在无研究负载时出现；不将该警告单独当作本次故障的因果证据。
- Windows WER 中的 WATCHDOG-20261102 转储是旧事件，不当作11月29日实验触发的TDR证据。
- `torch.cuda.max_memory_reserved()` 是分配器的缓存／逻辑存储统计。在本机WDDM/WSL下可大于显卡物理总显存；不得把该值写成物理VRAM占用，也不得据此把RTX5060误报为大显存显卡。

## 可比性限制

Seed43四组保留原expandable分配器；Seed44/45四组统一使用普通分配器。每个种子区组内部的四组设置一致，配对比较保留；跨种子方差同时包含本轮运行环境变化的可能影响。没有声称两个分配器具有逐位等价性，也没有为消除这个差异重跑已成功结果。

## 外部源码与公开问题参照

- [PyTorch v2.7.1 CUDA allocator source](https://github.com/pytorch/pytorch/blob/v2.7.1/c10/cuda/CUDACachingAllocator.cpp)：expandable段使用cuMemMap/cuMemSetAccess。安装构建的行号与公开Tag可能有差异；本地堆栈的函数名是直接定位依据。
- [PyTorch 2.7 CUDA memory documentation](https://docs.pytorch.org/docs/2.7/notes/cuda.html)：分配器设置与缓存内存含义。
- [NVIDIA论坛中的WSL VMM映射报告](https://forums.developer.nvidia.com/t/cumemsetaccess-failed-to-create-gpu-mapping/377584)：其他用户报告了相似的cuMemSetAccess NOT_READY；仅作相似现象线索，不作为本机归因证明。

完整故障快照、逐字段收据、C++堆栈和前后dmesg均随评审包保留。
"""
    with (HERE/"FAILURE_CAUSE_REPORT.md").open("x",encoding="utf-8") as f:f.write(text)
    print("FAILURE_REPORT_COMPLETE: allocator mapping + failure-time residency ENOMEM; first repaired full64 successful")


if __name__=="__main__":main()
