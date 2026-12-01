# Real-world 7-sequence canary — execution gate report

**Decision: BLOCKED_AT_GPU_PREFLIGHT.** The CPU-only data admission passed for all seven sequences, but no complete DROID-W or geometry-control sequence was produced. The planned paired comparison and trajectory metrics were therefore not run.

## Scope and preservation

Execution remained local to WSL at /home/lsuser/.local/share/gamecam-vo/envs/droid-w on the RTX 5060. No remote server or TASK011E/A5 job was contacted or inspected. No dataset was downloaded. Original archives were only read. Newly extracted data lives under the task's independent data_attempt02 directory; Bonn balloon was reused in place from datasets/Bonn/rgbd_bonn_balloon and hash-checked. DROID-W upstream files, production weights, and historical results were not edited. Only the task-local launcher under scripts/launch_droidw.py received an offline FiT3D loading adapter.

The adapter skips an unnecessary timm base-weight fetch because the locally cached FiT3D checkpoint is then strictly loaded over the entire model. A CPU-only loader smoke test passed: 175/175 state-dict keys matched, 22,057,344 parameters, and CUDA was not initialized. This changes no final model weights.

## Data admission

All seven rows in DATA_ADMISSION.csv report decoded-image PASS; input timestamps, GT association, resolution and intrinsics provenance are recorded there. Evaluator-match counts are not equal to raw RGB counts for every source, especially DROID-W's 100 ms GT sampling.

| Dataset / sequence | RGB or loader frames | Evaluator-matched RGB–GT pairs | Admission |
|---|---:|---:|---|
| DROID-W downtown1 | 1,427 | 689 | PASS |
| DROID-W downtown3 | 1,438 | 682 | PASS |
| TUM freiburg3_walking_xyz | 858 | 858 | PASS |
| TUM freiburg3_walking_halfsphere | 1,065 | 1,065 | PASS |
| Bonn crowd | 928 | 928 | PASS |
| Bonn balloon | 439 | 439 | PASS |
| TUM freiburg3_sitting_static | 705 | 705 | PASS |

See DATA_ADMISSION.csv, DATA_ADMISSION.json, and EXTRACTED_FILES_SHA256.csv for per-file evidence and timestamp-match details.

## GPU preflight results

RTX 5060 reports 8,151 MiB total. The initial official-buffer attempt (560) failed with CUDA out-of-memory during spawn/shared CUDA-tensor handoff. A separate 350 spawn attempt hit CUDA error: invalid resource handle. Single-process mode then exposed a missing Hub copy of the generic timm DINOv2 base weights before tracking; this was fixed only in the task-local launcher after validating the cached FiT3D fine-tuned checkpoint with strict CPU loading.

With that loader fix, buffer 350 began tracking but failed with CUDA OOM at projective reprojection around frame 60/1,427; sampled peak was 7,301 MiB and sampled minimum free memory was 596 MiB.

The final candidate, buffer 256, began tracking but reached 101/1,427 frames (7%). One-second GPU sampling recorded a peak of 7,776 MiB used and only 121 MiB free. The attempt was intentionally interrupted under the task's near-limit stop rule, and its partial logs and outputs were retained. GPU sampling can miss briefer peaks; these values are sampled observations, not a claim of exact instantaneous maximum.

The upstream DepthVideo allocates fixed-size state arrays directly from buffer, and its counter advances with inserted keyframes. It is not safe to lower the value further without establishing that the full sequence can fit and that this capacity change remains acceptable for the intended baseline comparison. No buffer was frozen as safe.

## Attempt ledger

EXECUTION_GATE_ATTEMPTS.csv records each unique attempt, status, sampled memory, elapsed time, last observed progress, and its separate output path. All attempts are preserved. Current GPU state and the detailed stop reason are in EXECUTION_GATE_STATUS.json.

## Research consequence

The data and local model environment are ready, but the 8 GiB GPU did not provide a safe full-sequence operating point at buffer 350 or 256 for the native DROID-W path. No pure-geometry arm was launched because a comparable native result did not pass the preflight gate. There are no valid ATE/RPE, path-ratio, scale-alignment, or native-versus-geometry conclusions from this stage.

Resume only after defining a safe local protocol. Lowering input resolution, changing keyframe capacity, or using another local GPU would change the execution conditions and must be made explicit before paired runs.
