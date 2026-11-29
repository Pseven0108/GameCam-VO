# 最终故障结论与缓存修复补充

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

# 本地 CUDA 失败原因与恢复措施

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
