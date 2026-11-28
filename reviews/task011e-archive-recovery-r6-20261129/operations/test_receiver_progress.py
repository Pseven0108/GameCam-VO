import json
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

import psutil

from receiver_progress import progress


class Progress(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.temp.name)
        self.root = self.base / 'archive'
        (self.root / 'transfer_tmp').mkdir(parents=True)
        self.target = dict(local_archive=str(self.root))

    def tearDown(self):
        self.temp.cleanup()

    def active(self, **kw):
        value = dict(status='ACTIVE', completed_files=3, active_path='test.gcz', active_attempt=1,
            worker_pid=psutil.Process().pid, worker_started=psutil.Process().create_time(),
            download_path=str(self.root / 'transfer_tmp/probe.partial'), expected_bytes=16384)
        value.update(kw)
        (self.base / 'ACTIVE_TRANSFER.json').write_text(json.dumps(value))

    def test_idle_is_not_fabricated_transfer(self):
        v = progress(self.base, self.target)
        self.assertEqual(v['downloaded_bytes'], 0)
        self.assertFalse(v['worker_alive'])

    def test_active_real_process_and_file_size(self):
        p = self.root / 'transfer_tmp/probe.partial'
        p.write_bytes(b'x' * 16384)
        self.active()
        v = progress(self.base, self.target)
        self.assertEqual(v['downloaded_bytes'], 16384)
        self.assertTrue(v['worker_alive'])
        self.assertEqual(v['completed_files'], 3)

    def test_process_identity_mismatch_is_not_progress(self):
        self.active(worker_started=0)
        self.assertFalse(progress(self.base, self.target)['worker_alive'])

    def test_foreign_temporary_path_rejected(self):
        self.active(download_path=str(self.base / 'elsewhere.partial'))
        with self.assertRaises(ValueError):
            progress(self.base, self.target)

    def test_real_child_transfer_observed(self):
        p = self.root / 'transfer_tmp/probe.partial'
        code = "import pathlib,sys,time;p=pathlib.Path(sys.argv[1]);f=p.open('xb');f.write(b'x'*4096);f.flush();time.sleep(.25);f.write(b'y'*12288);f.flush();time.sleep(.6);f.close()"
        child = subprocess.Popen([sys.executable, '-B', '-c', code, str(p)])
        try:
            self.active(worker_pid=child.pid, worker_started=psutil.Process(child.pid).create_time())
            observed = []
            deadline = time.monotonic() + 4
            while child.poll() is None and time.monotonic() < deadline:
                observed.append(progress(self.base, self.target)['downloaded_bytes'])
                time.sleep(.03)
            child.wait(timeout=4)
            self.assertIn(4096, observed)
            self.assertIn(16384, observed)
            self.assertEqual(child.returncode, 0)
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
