# TASK011E R5 TensorBoard

Viewer: http://127.0.0.1:16006/#scalars

Filter runs by R5. engineering_monitor_R5 shows read-only derived progress,
GPU readings, disk and snapshot archival. durations_R5 is completed runtime.
native_R5 contains byte-verified upstream event copies, currently mostly config text.
No fabricated ATE/RPE/loss or in-training GT scoring. Original viewer/history preserved.
The bridge reads remote event files at most once per120s; progress comes from a35s
read-only sampler. No changes to algorithms, RNG, frozen order or model environment.
