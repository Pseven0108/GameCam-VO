# Frozen field naming clarifications

The frozen protocol is retained byte-for-byte with SHA42f5c71fe4873c4c0a35b2af7e62d65c54d938c23f72cbc6e9a549d8fc783cdf.

- new_model_forwards=0 refers to Metric3D/FiT3D prior/feature models, whose existing verified caches were reused. The native tracking network did perform forward passes in each real run.
- minimum_past_agreements=2 means agreement of two conflict votes. The executable criterion is comparable_count>=2 and conflict_count>=2. It does not attenuate priors that agree across views.

No code, thresholds or outputs were modified to make these documentation clarifications. See the exact frozen source and per-run snapshots.
