"""Regression contracts for append-only continuation, not re-tests of BA math."""
import ast
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import resume_schedule as runner


class ResumeContracts(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((ROOT / "candidate/configs/PROTOCOL.json").read_text())
        self.new = json.loads((HERE / "RESUME_PROTOCOL.json").read_text())

    def test_no_old_complete_recomputed(self):
        self.assertEqual([r["run_id"] for r in self.new["keep_completed"]],
                         [r["run_id"] for r in self.old["schedule"][:4]])
        self.assertTrue(all(r["seed"] != 43 for r in self.new["schedule"]))

    def test_eight_exact_remaining_conditions(self):
        self.assertEqual(len(self.new["schedule"]), 8)
        self.assertEqual([(r["arm"],r["seed"],r["sequence"]) for r in self.new["schedule"]],
                         [(r["arm"],r["seed"],r["sequence"]) for r in self.old["schedule"][4:]])

    def test_failed_attempt_separate(self):
        r = self.new["schedule"][0]
        self.assertEqual(r["attempt"], "002")
        self.assertEqual(r["replaces_failed_attempt"], "A5_HI_GRID_JDSA_seed44_001")
        self.assertTrue((ROOT / "candidate/outputs" / r["replaces_failed_attempt"]).is_dir())

    def test_unstarted_attempts_keep_identity(self):
        self.assertEqual(self.new["schedule"][1:], self.old["schedule"][5:])

    def test_existing_completion_hashes(self):
        for r in self.new["keep_completed"]:
            self.assertEqual(runner.validate_complete(r)["trajectory_sha256"], r["trajectory_sha256"])

    def test_allocator_unchanged(self):
        for r in self.new["schedule"]:
            self.assertIn("PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True", runner.planned_command(r))

    def test_same_arguments(self):
        r = self.new["schedule"][0]
        cmd = runner.planned_command(r)
        self.assertEqual(cmd[-6:], ["--arm",r["arm"],"--seed",str(r["seed"]),"--attempt",r["attempt"]])

    def test_no_sealed_runner_edits(self):
        self.assertEqual(runner.sha(ROOT / "candidate/configs/PROTOCOL.json"), self.new["sealed_protocol_sha256"])
        freeze = json.loads((ROOT / "candidate/reports/RUN_INPUT_FREEZE_v2.json").read_text())
        for entry in freeze["files"]:
            p = entry["path"].replace("D:\\", "/mnt/d/").replace("D:/", "/mnt/d/").replace("\\", "/")
            if p.endswith(("/scripts/run_arm.py", "/run_wsl.py")):
                self.assertEqual(runner.sha(Path(p)), entry["sha256"])

    def test_observer_does_not_patch_tensor_functions(self):
        t = ast.parse((HERE / "run_observed.py").read_text())
        for n in ast.walk(t):
            if isinstance(n, ast.Assign):
                self.assertFalse(any(isinstance(x, ast.Attribute) and x.attr in {"ba","cat","setup_seed","dense_ba","run"} for x in n.targets))

    def test_no_remote_or_restart_commands(self):
        for name in ["run_observed.py", "resume_schedule.py", "gpu_probe.py"]:
            t = ast.parse((HERE / name).read_text())
            strings = [n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            self.assertFalse(any(x in {"ssh","scp","shutdown","reboot","--shutdown","--terminate"} for x in strings))

    def test_no_automatic_retry_loop(self):
        text = (HERE / "resume_schedule.py").read_text()
        self.assertNotIn("while ", text)
        self.assertIn("raise SystemExit(result.returncode)", text)
        self.assertIn('log.open("x"', text)
        self.assertIn("lifetime_attempts=13", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
