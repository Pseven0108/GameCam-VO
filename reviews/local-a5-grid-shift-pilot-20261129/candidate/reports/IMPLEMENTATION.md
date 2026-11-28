# 实现与复现

实际唯一数学变化：25列网格基矩阵追加1列有效像素常数，初始化shift=0。原求解器solve函数正文保持不变；模块阶段条件及A5本身保持不变。详见CANDIDATE_SOURCE_DIFF.patch。

CPU测试：`D:/aaa/envs/gamecam-vo/python.exe -B candidate/scripts/run_cpu_tests.py`。GPU唯一运行由launch_once.py调用独立run_wsl.py（本轮已执行，不应再次调用覆盖）。运行依赖已有只读导出源码、缓存、WSL droid-w环境及两个已有扩展；清单位于RUN_INPUT_FREEZE.json。完整包不含原始JPEG、权重、环境或.so二进制。
