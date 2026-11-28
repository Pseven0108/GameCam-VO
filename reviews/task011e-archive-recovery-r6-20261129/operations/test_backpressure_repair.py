"""CPU-only reproduction of slow healthy archives and genuine stalled receivers."""
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

import backpressure_repair as policy

FLOOR = 10 * 1024 ** 3


class WaitPolicy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / 'configs').mkdir()
        (self.root / 'configs/ATTEMPT_IDENTITY.json').write_text(json.dumps({'attempt_id': 'R6_test'}))
        self.now = 0
        self.release_at = 268
        self.progress = True
        self.stale = False
        self.foreign = False
        self.schema = True
        self.refresh()

    def tearDown(self):
        self.tmp.cleanup()

    def refresh(self):
        v = dict(attempt_id='other' if self.foreign else 'R6_test', when_unix=10000 + (0 if self.stale else self.now))
        if self.schema:
            v['archive_progress'] = dict(version=1, completed_files=7, active_path='one.gcz',
                active_attempt=1, worker_pid=12, downloaded_bytes=self.now * 4096 if self.progress else 0,
                worker_cpu_seconds=0)
        (self.root / 'ARCHIVE_RECEIVER.json').write_text(json.dumps(v))

    def sleep(self, seconds):
        self.now += seconds
        self.refresh()

    def run_wait(self, **kw):
        usage = lambda _: type('Usage', (), {'free': FLOOR + (1048576 if self.now >= self.release_at else 0)})()
        with patch.object(policy.time, 'monotonic', lambda: self.now), \
             patch.object(policy.time, 'time', lambda: 10000 + self.now), \
             patch.object(policy.time, 'sleep', self.sleep), \
             patch.object(policy.shutil, 'disk_usage', usage):
            return policy.wait_for_archive_space(self.root, FLOOR + 1048576, **kw)

    def test_healthy_268_second_transfer_survives_old_120_second_limit(self):
        self.assertEqual(self.run_wait(), 268)
        events = [json.loads(x) for x in (self.root / 'ARCHIVE_BACKPRESSURE.jsonl').read_text().splitlines()]
        self.assertEqual(events[-1]['status'], 'SPACE_AVAILABLE')
        self.assertTrue(all(x['safety_floor_bytes'] == FLOOR for x in events))

    def test_heartbeat_alone_cannot_hide_no_progress(self):
        self.progress = False
        self.release_at = 10000
        with self.assertRaisesRegex(RuntimeError, 'progress stalled'):
            self.run_wait(stall_seconds=130)
        self.assertEqual(self.now, 130)

    def test_absolute_limit_even_with_progress(self):
        self.release_at = 10000
        with self.assertRaisesRegex(RuntimeError, 'absolute backpressure'):
            self.run_wait(maximum_seconds=150)

    def test_stale_receiver_stops(self):
        self.stale = True
        with self.assertRaisesRegex(RuntimeError, 'stale/foreign'):
            self.run_wait()
        self.assertEqual(self.now, 91)

    def test_foreign_attempt_stops(self):
        self.foreign = True
        self.refresh()
        with self.assertRaisesRegex(RuntimeError, 'stale/foreign'):
            self.run_wait()

    def test_missing_progress_certificate_stops(self):
        self.schema = False
        self.refresh()
        with self.assertRaisesRegex(RuntimeError, 'missing verifiable progress'):
            self.run_wait()

    def test_already_available_space_needs_no_wait(self):
        self.release_at = 0
        self.assertEqual(self.run_wait(), 0)

    def test_floor_cannot_be_lowered(self):
        with self.assertRaises(ValueError):
            policy.wait_for_archive_space(self.root, FLOOR - 1)

    def test_zero_deadline_rejected(self):
        with self.assertRaises(ValueError):
            self.run_wait(maximum_seconds=0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
