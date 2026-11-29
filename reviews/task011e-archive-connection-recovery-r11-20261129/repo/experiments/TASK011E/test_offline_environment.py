"""Regression for the R7 missing-environment failure; no model/GPU import."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from offline_environment import DATA, runtime_environment, install_runtime_environment


class OfflineEnvironmentTests(unittest.TestCase):
    def test_stale_user_cache_is_replaced(self):
        env = runtime_environment('/tmp/task', {'HF_HOME': '/wrong', 'HF_HUB_OFFLINE': '0'})
        self.assertEqual(env['HF_HOME'], DATA + '/huggingface')
        self.assertEqual(env['HUGGINGFACE_HUB_CACHE'], DATA + '/huggingface/hub')
        self.assertEqual(env['HF_HUB_CACHE'], env['HUGGINGFACE_HUB_CACHE'])
        self.assertEqual(env['HF_HUB_OFFLINE'], '1')

    def test_device_and_protocol_environment_are_preserved(self):
        original = {'CUDA_VISIBLE_DEVICES': '0', 'TASK011D_RUNTIME_JOB': 'job', 'SEED': '43'}
        env = runtime_environment('/tmp/task', original)
        for key, value in original.items():
            self.assertEqual(env[key], value)
        self.assertNotIn('HF_HOME', original)

    def test_real_fresh_interpreter_inherits_offline_cache(self):
        env = runtime_environment('/tmp/task', os.environ)
        code = ('import os,json; print(json.dumps({k:os.environ.get(k) for k in '
                '["HF_HOME","HUGGINGFACE_HUB_CACHE","HF_HUB_CACHE","TORCH_HOME",'
                '"HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE"]}))')
        actual = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code], env=env, text=True))
        self.assertEqual(actual, {key: env[key] for key in actual})
        self.assertEqual(actual['TORCH_HOME'], DATA + '/torch_hub')

    def test_install_creates_only_attempt_tmp(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, clear=False):
            result = install_runtime_environment(directory)
            self.assertTrue((Path(directory) / 'tmp').is_dir())
            self.assertEqual(os.environ['HF_HOME'], result['HF_HOME'])
            self.assertEqual(os.environ['TMPDIR'], str(Path(directory) / 'tmp'))


if __name__ == '__main__':
    unittest.main()
