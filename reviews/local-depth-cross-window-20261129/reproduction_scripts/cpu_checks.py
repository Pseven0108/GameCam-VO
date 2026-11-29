"""Frozen math regression plus new cross-window pipeline admission."""
import ast
import json
import os
from pathlib import Path
import sys
import unittest
import numpy as np

os.environ["CUDA_VISIBLE_DEVICES"]="-1"
ROOT=Path(__file__).resolve().parent;TASK=ROOT/"candidate"
OLD=ROOT.parent/"GameCam-VO-DEPTH-CANDIDATE-REPEAT-20261129"
sys.path[:0]=[str(TASK/"src"),str(ROOT)]
import torch
from run_wsl import command,POLICY


class CrossWindowContracts(unittest.TestCase):
    def setUp(self):self.p=json.loads((TASK/"configs/PROTOCOL.json").read_text())
    def test_budget_36(self):self.assertEqual(len(self.p["schedule"]),36)
    def test_every_window_seed_arm_exactly_once(self):
        cells={(r["window"],r["seed"],r["arm"]) for r in self.p["schedule"]}
        self.assertEqual(len(cells),36)
        for w in self.p["windows"]:
            for seed in [43,44,45]:self.assertEqual({r["arm"] for r in self.p["schedule"] if r["window"]==w["window"] and r["seed"]==seed},set(self.p["arms"]))
    def test_exact_candidate_set(self):self.assertEqual(self.p["arms"],["BASE","A5","SPLAT_JDSA","A5_HI_GRID_JDSA"])
    def test_no_original_development_window(self):self.assertTrue(all(w["sequence"]!="004" for w in self.p["windows"]))
    def test_no_new_seeds(self):self.assertEqual(self.p["seeds"],[43,44,45])
    def test_uniform_memory_policy(self):
        self.assertEqual(self.p["allocator"],POLICY);self.assertEqual(self.p["allocator_fraction"],.8)
        self.assertIn("PYTORCH_CUDA_ALLOC_CONF="+POLICY,command("observed_entry.py",[]))
    def test_math_byte_identical(self):
        for p in (TASK/"src").glob("*.py"):self.assertEqual(p.read_bytes(),(OLD/"candidate/src"/p.name).read_bytes())
    def test_native_source_byte_identical(self):
        for p in (ROOT/"upstream/DROID-W").rglob("*"):
            if p.is_file():self.assertEqual(p.read_bytes(),(OLD/"upstream/DROID-W"/p.relative_to(ROOT/"upstream/DROID-W")).read_bytes())
    def test_runner_only_two_identity_substitutions(self):
        old=(TASK/"scripts/sealed_run_arm.py").read_text()
        expected=old.replace("f'{a.arm}_seed{a.seed}_{a.attempt}'","f'{WINDOW}__{a.arm}_seed{a.seed}_{a.attempt}'").replace("protocol['order']","protocol['arms']")
        self.assertEqual(expected,(TASK/"scripts/run_arm.py").read_text())
    def test_cache_forward_code_identical(self):
        self.assertEqual((TASK/"scripts/cache_local.py").read_bytes(),(ROOT.parent/"GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/scripts/cache_local.py").read_bytes())
    def test_fixed_protocol_parameters(self):
        self.assertEqual((self.p["frames"],self.p["buffer"],self.p["stride"],self.p["image_hw"],self.p["gamma_depth"]),(64,96,1,[360,640],.01))
    def test_input_ids_and_gt_mapping(self):
        for w in self.p["windows"]:
            folder=TASK/"data"/w["window"];m=json.loads((folder/"INPUT_MANIFEST.json").read_text())
            ids=[r["rgb_id"] for r in m["frames"]]
            self.assertEqual(ids,list(range(w["rgb_start"],w["rgb_end"]+1)))
            self.assertTrue(all(r["camera_id"]==r["rgb_id"]-1 for r in m["frames"]))
            with np.load(folder/"offline_gt.npz",allow_pickle=False) as z:
                np.testing.assert_array_equal(z["rgb_ids"],ids);np.testing.assert_array_equal(z["camera_ids"],np.asarray(ids)-1)
                self.assertEqual(z["gt_c2w"].shape,(64,4,4));self.assertTrue(np.isfinite(z["gt_c2w"]).all())
    def test_no_gt_in_model_runtime(self):
        for name in ["scripts/runtime_local.py","scripts/run_arm.py","scripts/cache_local.py"]:
            self.assertNotIn("offline_gt",(TASK/name).read_text())
    def test_no_remote_or_environment_mutation_in_launcher(self):
        for path in [ROOT/"run_wsl.py",ROOT/"run_study.py",ROOT/"observed_entry.py"]:
            strings=[x.value for x in ast.walk(ast.parse(path.read_text())) if isinstance(x,ast.Constant) and isinstance(x.value,str)]
            self.assertFalse(any(x in {"ssh","scp","shutdown","reboot","--shutdown","nvcc","pip","conda"} for x in strings))
    def test_original_seed_path(self):
        text=(TASK/"scripts/run_arm.py").read_text();self.assertIn("setup_seed(a.seed)",text);self.assertIn("cfg['setup_seed']=a.seed",text)
    def test_early_failures_not_replaced(self):
        self.assertIn("replacing unsuccessful windows",self.p["forbidden"])
        text=(ROOT/"run_study.py").read_text();self.assertIn("STOP_ENGINEERING_FAILURE",text);self.assertIn("INITIALIZATION_NOT_COMPLETED",text)
    def test_not_blind_or_independent_seeds_claim(self):
        self.assertTrue(all("not a blind" in w["historical_baseline_exposure"] for w in self.p["windows"]))
        self.assertIn("windows—not seeds",self.p["aggregation"])
    def test_no_cuda_initialized(self):self.assertFalse(torch.cuda.is_initialized())


suite=unittest.defaultTestLoader.discover(str(TASK/"tests"))
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(CrossWindowContracts))
with (TASK/"reports/CPU_TEST_LOG.txt").open("x") as f:
    result=unittest.TextTestRunner(stream=f,verbosity=2).run(suite)
record=dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),successful=result.wasSuccessful(),cuda_initialized=torch.cuda.is_initialized())
with (TASK/"reports/CPU_TEST_RESULTS.json").open("x") as f:json.dump(record,f,indent=2)
print(json.dumps(record));raise SystemExit(not result.wasSuccessful())
