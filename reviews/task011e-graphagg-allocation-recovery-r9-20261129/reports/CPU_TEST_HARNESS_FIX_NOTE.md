# Linux test temporary-directory correction

The first Linux CPU regression invocation ran 96 tests and reported 25 errors.
Snapshot tests used the default system `/tmp`, whose filesystem did not meet the
unchanged 10 GiB free-space guard. The production data filesystem was above the
guard. No model was launched by this test invocation.

TMPDIR alone was insufficient because the snapshot tests have a separate
TASK011E_TEST_TMP override and otherwise explicitly select `/tmp`. That run
reported the same 25 errors; its full log is preserved separately.

The admission test harness now sets TASK011E_TEST_TMP and TMPDIR/TEMP/TMP to an
independent directory under the R9 data root. The safety floor and all test
assertions remain intact.
The following recorded regression is the actual rerun on that filesystem.
