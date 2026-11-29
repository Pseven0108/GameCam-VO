# TASK011E R9 — GraphAgg allocation recovery

Date: 2026-11-29, Asia/Shanghai. This is an engineering continuation record,
not the final scientific result of the 285-run study.

## Preserved progress and observed failure

R8 stopped on order 80, `s43_val_039_00350-00413_A0`, at 45/64 input
frames. The first 79 completed jobs remain sealed and are reused by reference.
R8's failed run is retained separately, including 35 archived snapshot files.

The recorded GraphAgg call 60 had an unchanged dense inverse index spanning
0–14 and source shape `[1,55,128,45,80]`. A valid minimal output contains
6,912,000 FP16 elements (13,824,000 bytes). Nevertheless, the native automatic
size path attempted a 9562.65 GiB allocation inside `torch.zeros`, following
`int(broadcast(index).max()) + 1`. This is not evidence that the intended
GraphAgg result needs more than 24 GB.

The underlying cause of the erroneous size is **not established**. A fresh
isolated GPU process did not reproduce the invalid maximum with the saved
indices and synthetic source values. No claim of a proven driver, GPU hardware,
or upstream reduction defect is made.

## Minimal engineering change

Only the independent R9 task adapter changes. After validating the same compact
inverse map on CPU, it explicitly supplies `dim_size=max(index)+1` to the same
installed `torch_scatter.scatter_mean`. The original feature/index tensors,
native scatter accumulation, counts and division are unchanged. The wrapper
checks the returned shape/dtype/device and verifies the index hash again.

Invalid, sparse, negative, non-integer, mismatched or unexpectedly large inverse
maps fail closed; no clipping, replacement or output fabrication is performed.
The earlier observer-only default remains available and regression tested.

No BA formula, CUDA extension, frozen DROID-W source, model weight, arm
configuration, seed, image, sampling rule or execution order changes. The study
remains 19 windows × 5 arms × 3 seeds, 640×360, stride 1, buffer 500.

## Validation actually performed

- Initial isolated GPU diagnosis: 2 saved real index/shape contexts, 12 repeats
  each; all 24 original/explicit-size exact-sum synthetic outputs were bitwise
  equal and matched independent CPU float32 mean followed by FP16 rounding.
- Local CPU regression: 96 tests run, 19 skipped because Windows lacks the
  historical-directory symlink fixture privilege.
- Server Linux CPU regression: **96/96 passed, no skips**.
- Deployed R9 wrapper vs installed native scatter: **12/12 bitwise-equal GPU
  pairs** using saved real indices and synthetic FP16 features.
- Linux test temporary-directory failures are retained in a separate note and
  log; the 10 GiB guard was never relaxed.
- Formal preflight verified all 79 previous successes, all 19 input caches,
  frozen source/extension identities, live GPU resources, and archive heartbeat.

Operator checks use synthetic features and do not establish bitwise equality
of full SLAM trajectories. R9 is an allocation-path mitigation whose live
continuation must be assessed separately.

## Continuation and monitoring

Independent attempt: `R9_0bfeaf073183444e96d622d2debed3e1`.

The sequence resumes once from order 80 and retains the original remaining
order. No successful job is rerun. A new engineering failure stops the sequence
without automatic retry or skip. The remote 10 GiB safety floor, verified local
snapshot archiving, and offline model-cache environment remain active.

Local TensorBoard observers are moved to the R9 source. Completed full64
trajectory comparisons, A0 pre-BA source-keyframe-subset ATE, and engineering
progress stay distinct. The subset ATE is not a full64 final score. Browser
rendering is not claimed unless actually observed.

Latest live evidence: `CURRENT_REPAIR_STATUS.json` and `progress/STATUS_*.json`.
The instance is kept online; shutdown is not authorized.
