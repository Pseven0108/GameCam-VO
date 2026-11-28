# Prospective auxiliary JDSA specification

Written before any JDSA trajectory is scored. The approved protocol remains unchanged.

Each new RGB input invokes at most one fixed-pose joint disparity/scale update, before the first frontend main-loop local BA for that RGB. Further BA calls for the same input reuse the alignment without repeating the auxiliary solve. Per-keyframe alignment variables are keyed by original input timestamp, surviving slot removals safely.

The auxiliary residual is `d - B s`; `B=[raw_inverse_depth,1]` for scale+shift, or `B=raw_inverse_depth * bilinear_5x5_basis` for the grid. Invalid raw-prior pixels have zero basis and take the eta route. `beta=0.01*strength*valid`, and `C=Cg+beta+(1-valid*strength)*eta`. The scale-block damping is added before Schur elimination, following the cited HI-SLAM2 auxiliary solver. A5 controls multiply the prior factor in both the auxiliary solve and the subsequent native BA.

A whole source proposal is rejected if its corrected valid prior is nonpositive. Accepted disparity proposals retain DROID-W's `1e-5` floor, with all floor events counted. Nonfinite inputs, factorization failures and invalid state stop the arm. There is no GT-guided rejection or tuning.

The raw `video.mono_disps` is preserved. A temporary corrected copy is supplied only during the specified local phase. Initialization, final BA and Filler follow the original runtime. Source code and installed/native A5 extensions are unchanged. A separate diagnostic exporter calls the unchanged native projective kernel to read Cg/bg, including current learned weights and UBA.

This is a DROID-Splat/HI-SLAM2-inspired module transfer. Unlike the author systems, it retains DROID-W's subsequent joint pose/depth/U BA instead of replacing its full optimization schedule with alternating motion-only BA and JDSA. Scores cannot be presented as reproducing either author system.
