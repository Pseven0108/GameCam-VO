# Official source to transferred module

All inspected source exports and candidates are isolated in the local sweep directory.

| Module | Frozen source | Actual scope |
|---|---|---|
| DROID-W | c3414af6047d06bafc1a6645d09f23247f3b2cdc | Original Tracker, UBA/U, final BA, Filler; prior models are cached in all arms |
| UniDepthV2 | lpiccinelli-eth/UniDepth 8d8cfe4c7ee15297099983607febf0d4f32eb3d6 | Strictly loaded current V2 official weights, known K, official infer at resolution_level0, own estimated-error rank as separate candidate |
| DROID-Splat | f0cb0316e1ee7f88f8a63c37a6fe19dd623e6eb2 | Fixed-pose joint disparity + frame scale/shift concept; original+DROID-W main BA or A5+DROID-W main BA follows |
| HI-SLAM2 | 76c833c7d8ed474f0f3ba18056c1803e032a537f | Fixed-pose joint disparity + bilinear 5x5 scale grid concept; no shift |
| Video Depth Anything | DepthAnything/Video-Depth-Anything 4f5ae23172ba60fd7bc11ef671cca678842c7072 | Official experimental causal streaming API, small metric checkpoint, single-frame-cache-reset and independent flip-cache controls |
| Scalix | arXiv:2608.17553v1 | Admission only: official trained heads/weights not verified; no invented replacement |

Primary source references:

- UniDepthV2 semantics: https://github.com/lpiccinelli-eth/UniDepth/blob/8d8cfe4c7ee15297099983607febf0d4f32eb3d6/assets/docs/V2_README.md . Confidence is relative estimated scale-invariant log error, not a calibrated variance.
- UniDepthV2 interface: https://github.com/lpiccinelli-eth/UniDepth/blob/8d8cfe4c7ee15297099983607febf0d4f32eb3d6/unidepth/models/unidepthv2/unidepthv2.py . RGB uint8 is normalized internally; K is supplied; points Z is exported as depth.
- DROID-Splat `src/depth_video.py::ba_prior` and `src/geom/ba.py`, exported locally. The author implementation alternates motion-only BA/JDSA and resets the prior. Our protocol instead adds a single auxiliary JDSA before unchanged native joint BA: concept transfer, not full reproduction.
- HI-SLAM2 `hislam2/geom/ba.py::{JDSA,get_prior_depth_aligned}` and `hislam2/geom/chol.py::schur_solve_mono_prior`. The scale-block damping is applied before depth elimination. Our geometry weights retain DROID-W UBA, an explicit system difference.
- VDA source/readme: https://github.com/DepthAnything/Video-Depth-Anything/tree/4f5ae23172ba60fd7bc11ef671cca678842c7072 . Streaming is explicitly experimental/training-free and is not an offline-model-equivalence claim. No future RGB is used in this sweep.
- Scalix: https://arxiv.org/html/2608.17553v1 and https://petropoulakispanagiotis.github.io/ . See separate admission report.

Reuse policy: the old scale-only and Cauchy negative pilots remain unchanged. The old cross-view-consistency result is retained as historical context, never silently pooled into this batch. Shared baseline/dependency/weight/cache files are read-only and checked against the protection inventory.
