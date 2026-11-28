# Scalix admission: unavailable for a faithful pretrained-module transplant

Evidence checked during this local task, 2026-11-28/29.

- Primary paper: https://arxiv.org/html/2608.17553v1 . Its abstract says the code will be released upon acceptance. The method adds separately trained per-pixel depth uncertainty and per-frame scale uncertainty heads, supervised in the metric-depth domain. These are not the same as an uncalibrated confidence score or flip disagreement.
- Author publication page: https://petropoulakispanagiotis.github.io/ . It lists the paper/HTML/PDF, without a code or pretrained-weight link for Scalix at inspection.
- Targeted searches for the exact paper/title, authors, GitHub and weights did not locate a verifiable official release of these trained heads. This is an availability finding with the checked sources, not a proof that no other implementation exists.

Decision: BLOCKED_OFFICIAL_HEAD_AND_WEIGHTS_NOT_VERIFIED. Do not invent a randomly initialized head, rename another gate as Scalix, or train against unadmitted VIPER depth GT. No inference arm is counted as completed. A source/weight release plus independent depth-supervision admission is needed before faithful integration.

The scale+shift and grid experiments implement separately documented DROID-Splat/HI-SLAM2 concepts, not a substitute Scalix reproduction.
