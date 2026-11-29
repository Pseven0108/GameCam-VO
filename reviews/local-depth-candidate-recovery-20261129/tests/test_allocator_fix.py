import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from continue_after_allocator_fix import fixed_command


class AllocatorFixContracts(unittest.TestCase):
    def setUp(self):
        self.p = json.loads((HERE / "ALLOCATOR_FIX_PROTOCOL.json").read_text(encoding="utf-8"))

    def test_only_process_allocator_environment_changed(self):
        from resume_schedule import planned_command
        row = self.p["schedule"][0]
        old, new = planned_command(row), fixed_command(row)
        diff = [(a,b) for a,b in zip(old,new) if a != b]
        self.assertEqual(diff, [("PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True",
                                 "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False")])

    def test_new_attempt_and_preserved_failures(self):
        row = self.p["schedule"][0]
        self.assertEqual(row["run_id"], "A5_HI_GRID_JDSA_seed44_003")
        for rid in row["replaces_failed_attempts"]:
            self.assertTrue((HERE.parent / "candidate/outputs" / rid).is_dir())
            self.assertFalse((HERE.parent / "candidate/outputs" / rid / "COMPLETE.json").exists())

    def test_original_conditions_and_order(self):
        old = json.loads((HERE.parent / "candidate/configs/PROTOCOL.json").read_text(encoding="utf-8"))
        self.assertEqual([(r["arm"],r["seed"],r["sequence"]) for r in self.p["schedule"]],
                         [(r["arm"],r["seed"],r["sequence"]) for r in old["schedule"][4:]])

    def test_fault_is_recorded_at_allocator_and_residency(self):
        path = HERE / "diagnostics/A5_HI_GRID_JDSA_seed44_002"
        receipt = json.loads((path / "OBSERVER_RECEIPT.json").read_text(encoding="utf-8"))
        self.assertIn("ExpandableSegment", receipt["error"])
        self.assertIn("setAccess", receipt["error"])
        self.assertIn("dxgkio_make_resident: Ioctl failed: -12", (path / "DMESG_AFTER.txt").read_text(encoding="utf-8"))

    def test_no_equivalence_or_same_allocator_overclaim(self):
        self.assertTrue(self.p["allocator_only_execution_deviation"])
        self.assertIn("No bitwise equivalence claimed", self.p["inference_limit"])

