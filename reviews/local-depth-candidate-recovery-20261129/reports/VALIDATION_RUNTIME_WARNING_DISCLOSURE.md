# Additional runtime validation correction

The first independent-validation invocation stopped on an added blanket assertion that every recovered successful run had zero new kernel residency warnings. It found one `make_resident -12` line in `A5_HI_GRID_JDSA_seed44_003`, the ordinary/unbounded-cache run that completed before the final cache-budget fix. This was not an ATE/RPE mismatch or failed original frozen admission criterion.

The validation now records this warning explicitly, retains the successful trajectory without recomputing or replacing it, and separately requires zero new residency errors for all seven runs using the final bounded-cache policy. All eight run-by-run counts are retained in INDEPENDENT_VALIDATION.json. The final report classifies the unbounded completed run as having a resource warning and discloses the heterogeneous policies; no clean-runtime claim is made for it.

The original four seed43 completions have no newly collected kernel logs and are not retroactively certified warning-free. Numerical scoring remains independent of this runtime observation. No metric tolerance or algorithm parameter was changed.
