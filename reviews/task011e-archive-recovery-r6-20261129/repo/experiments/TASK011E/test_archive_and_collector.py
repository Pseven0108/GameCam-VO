"""CPU-only complete Collector/FSR-reader/archive/reuse integration tests."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
import torch
from archive_store import store_file,ArchivedFile
from stream_snapshot_io import save_snapshot,load_snapshot,state_manifest,compare_manifests,file_sha
from test_stream_snapshot_io import fixture

BASE=Path(__file__).resolve().parent
TASK=BASE/'repo/experiments/TASK011E'
if not TASK.exists():TASK=BASE

def collector_module():
    spec=importlib.util.spec_from_file_location('r4_test_collector',TASK/'collect_snapshots.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


class ArchiveCollectorTests(unittest.TestCase):
    def setUp(self):
        root=Path(os.environ.get('TASK011E_TEST_TMP','D:/aaa/tmp/gamecam-vo' if os.name=='nt' else '/tmp'));root.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='task011e-r4-integration-',dir=root);self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_complete_collector_continuous_snapshots_and_legacy_30_hashes(self):
        module=collector_module();value=fixture()
        collector=module.SnapshotCollector(self.root/'snapshots','SYNTHETIC_ONLY',43,synthetic=True,attempt_id='SYNTHETIC_R4')
        for index in range(3):
            path=collector.capture(module.MAIN,value['args'],True,value['a5'],value['a7'],value['native_valid'],{'synthetic':True})
            restored=load_snapshot(path)
            self.assertEqual(restored['call'],index)
            self.assertEqual(module.argument_manifest(restored['args']),module.argument_manifest(value['args']))
        rows=[json.loads(line) for line in (collector.root/'SNAPSHOT_INDEX.jsonl').read_text().splitlines()]
        self.assertEqual([row['call'] for row in rows],[0,1,2]);self.assertTrue(all(row['full_restore_verified'] for row in rows))
        self.assertTrue(rows[0]['original_device_restore_verified']);self.assertFalse(list(collector.root.glob('*.pt')))
        self.assertFalse(list(collector.root.glob('*.partial')))
    def test_collector_duplicate_attempt_directory_rejected(self):
        module=collector_module();path=self.root/'snapshot'
        module.SnapshotCollector(path,'SYNTHETIC_ONLY',43,synthetic=True,attempt_id='X')
        with self.assertRaises(FileExistsError):module.SnapshotCollector(path,'SYNTHETIC_ONLY',43,synthetic=True,attempt_id='X')
    def test_collector_preserves_eligibility(self):
        module=collector_module();value=fixture();collector=module.SnapshotCollector(self.root/'snapshot','SYNTHETIC_ONLY',43,synthetic=True)
        self.assertIsNone(collector.capture('INITIALIZATION',value['args'],True,None,None,None,None))
        self.assertIsNone(collector.capture(module.MAIN,value['args'],False,None,None,None,None))
        self.assertEqual(collector.count,0)
    def test_collector_rejects_changed_alpha(self):
        module=collector_module();value=fixture();args=list(value['args']);args[20]=.1
        collector=module.SnapshotCollector(self.root/'snapshot','SYNTHETIC_ONLY',43,synthetic=True)
        with self.assertRaises(ValueError):collector.capture(module.MAIN,args,True,value['a5'],value['a7'],value['native_valid'],{})
    def test_archive_reconstructs_same_compressed_and_raw_SHA(self):
        value=fixture();source=self.root/'source.gcz';receipt=save_snapshot(value,source)
        manifest=store_file(source,self.root/'archive','snapshots/0.gcz',receipt['sha256'],receipt['bytes'],snapshot=True)
        with ArchivedFile(manifest) as archived:self.assertEqual(archived.read(),source.read_bytes())
        restored=load_snapshot(manifest,expected=receipt)
        compare_manifests(state_manifest(value),state_manifest(restored))
    def test_archive_reader_after_transferred_temporary_removed(self):
        source=self.root/'source.gcz';value=fixture();receipt=save_snapshot(value,source)
        manifest=store_file(source,self.root/'archive','snapshots/0.gcz',receipt['sha256'],receipt['bytes'],snapshot=True)
        source.unlink()  # Only this test's newly created disposable copy.
        restored=load_snapshot(manifest,expected=receipt)
        compare_manifests(state_manifest(value),state_manifest(restored))
    def test_dedup_does_not_duplicate_stable_full_storages(self):
        generator=torch.Generator().manual_seed(218)
        stable=torch.randint(0,256,(9*1024**2,),dtype=torch.uint8,generator=generator)
        manifests=[]
        for index in range(2):
            source=self.root/f'source{index}.gcz';receipt=save_snapshot(dict(stable=stable,call=index),source)
            manifests.append(store_file(source,self.root/'archive',f'snapshot/{index}.gcz',receipt['sha256'],receipt['bytes'],snapshot=True))
        first=json.loads(manifests[0].read_text());second=json.loads(manifests[1].read_text())
        self.assertLess(second['new_unique_object_bytes'],first['new_unique_object_bytes']//3)
        for manifest in manifests:
            value=load_snapshot(manifest);self.assertTrue(torch.equal(value['stable'],stable))
    def test_corrupted_local_object_is_rejected(self):
        source=self.root/'source.gcz';receipt=save_snapshot(fixture(),source)
        manifest=store_file(source,self.root/'archive','snapshots/0.gcz',receipt['sha256'],receipt['bytes'],snapshot=True)
        info=json.loads(manifest.read_text());digest=info['segments'][1]['sha256']
        path=self.root/'archive/objects'/digest[:2]/(digest+'.bin');raw=bytearray(path.read_bytes());raw[0]^=1;path.write_bytes(raw)
        with self.assertRaises(ValueError):load_snapshot(manifest,expected=receipt)
    def test_archival_cannot_overwrite_conflicting_logical_path(self):
        source=self.root/'source.gcz';receipt=save_snapshot(fixture(),source)
        store_file(source,self.root/'archive','snapshots/0.gcz',receipt['sha256'],receipt['bytes'],snapshot=True)
        with self.assertRaises(ValueError):store_file(source,self.root/'archive','snapshots/0.gcz','0'*64,receipt['bytes'],snapshot=True)
    def test_generic_native_output_archive_is_byte_exact(self):
        source=self.root/'video.npz';source.write_bytes(os.urandom(12345));digest=file_sha(source)
        manifest=store_file(source,self.root/'archive','runs/job/native/video.npz',digest,source.stat().st_size)
        with ArchivedFile(manifest) as reader:self.assertEqual(reader.verify_file(),digest);self.assertEqual(reader.read(),source.read_bytes())


if __name__=='__main__':unittest.main(verbosity=2)
