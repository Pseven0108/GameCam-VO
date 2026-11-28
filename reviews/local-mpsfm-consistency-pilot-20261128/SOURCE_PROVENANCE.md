# Primary references

- DROID-W frozen commit:c3414af6047d06bafc1a6645d09f23247f3b2cdc. Git blob verification and checkpoint hashes: candidate/reports/SOURCE_AND_ASSET_AUDIT_V2.json.
- MP-SfM official source, fixed commit fa49640862391437865b2fd89ca3db3e6948b63b:
  https://github.com/cvg/mpsfm/blob/fa49640862391437865b2fd89ca3db3e6948b63b/mpsfm/sfm/mapper/depthconsistency.py
- MP-SfM paper, CVPR2025: https://openaccess.thecvf.com/content/CVPR2025/papers/Pataki_MP-SfM_Monocular_Surface_Priors_for_Robust_Structure-from-Motion_CVPR_2025_paper.pdf

Only the occlusion-aware consistency idea is adapted. Local formulas, thresholds, soft gate and mass-matched comparator are our declared experimental implementation. A5 extension source is copied for review; its installed binary is reused read-only and identified by SHA256, not bundled.
