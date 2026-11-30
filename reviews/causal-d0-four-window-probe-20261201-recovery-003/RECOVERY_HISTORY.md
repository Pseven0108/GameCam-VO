# Recovery history

The earlier failed attempts are retained and were not overwritten.

- Initial attempt stopped before model initialization because the isolated runtime omitted the locked `scale_state.py` import.
- Recovery attempt R002 stopped after 12 frames when `Proxy.ba` accessed `self.arm` and delegated it to the native backend.
- Recovery-002 stopped at pre-run validation because the freeze script expected singular `source_failed_attempt` while metadata contained `source_failed_attempts`; that wave started zero GPU runs.
- Recovery-003 used the locked `scale_state.py`, bound `Proxy.ba` through the observer arm, and provided the expected recovery metadata alias. It completed all four authorized windows with zero failures and no automatic retry.

See the run receipts and `RUN_LEDGER.csv` under `expanded/` for the completed attempts. The full local recovery context is retained outside this public review folder; this note omits workstation-specific paths.
