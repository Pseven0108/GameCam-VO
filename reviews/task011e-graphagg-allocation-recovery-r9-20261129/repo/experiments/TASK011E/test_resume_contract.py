"""Synthetic CPU tests for strict reuse and R4-only reclamation boundaries."""
import hashlib
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
from archive_contract import reclaim_verified,safe_source,verify_reference
from resume_support import verify_reused_successes
from stream_snapshot_io import file_sha


class ResumeContract(unittest.TestCase):
    def setUp(self):
        root=Path(os.environ.get('TASK011E_TEST_TMP','D:/aaa/tmp/gamecam-vo' if os.name=='nt' else '/tmp'));root.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='task011e-r4-contract-',dir=root);self.root=Path(self.tmp.name)
        self.task=self.root/'R4';(self.task/'configs').mkdir(parents=True)
        self.stage=dict(attempt_id='SYNTHETIC_R4',snapshot_relative_root='fixed_state/snapshots/SYNTHETIC_R4')
        (self.task/'configs/ATTEMPT_IDENTITY.json').write_text(json.dumps(self.stage))
    def tearDown(self):self.tmp.cleanup()
    def reused(self):
        source=self.root/'R3';registry=[]
        for arm in ('A4','A7','A5'):
            key='s43_val_038_00448-00511_'+arm;run='runs/43/val_038_00448-00511/'+arm;ledger='execution_ledger/'+key
            output=source/run/'trajectory.txt';output.parent.mkdir(parents=True);output.write_bytes(arm.encode())
            value=dict(status='COMPLETE',job_key=key,arm=arm,seed=43,artifacts=[dict(path=output.relative_to(source).as_posix(),bytes=2,sha256=file_sha(output))])
            terminal=source/ledger/'TERMINAL.json';terminal.parent.mkdir(parents=True);terminal.write_text(json.dumps(value))
            for relative in (run,ledger):
                linked=self.task/relative;linked.parent.mkdir(parents=True,exist_ok=True)
                try:linked.symlink_to(source/relative,target_is_directory=True)
                except OSError as error:self.skipTest('Symlink test requires OS support: '+str(error))
            registry.append(dict(job_key=key,source_stage=str(source),terminal_sha256=file_sha(terminal),terminal=value,run_relative=run,ledger_relative=ledger))
        failed='synthetic_next_failed'
        failed_terminal=source/'execution_ledger'/failed/'TERMINAL.json'
        failed_terminal.parent.mkdir(parents=True)
        failed_terminal.write_text(json.dumps(dict(status='ENGINEERING_FAILURE',job_key=failed)))
        (self.task/'configs/RESUME_REGISTRY.json').write_text(json.dumps(dict(reused_jobs=registry,
            approved_reuse_prefix=3,source_task=str(source),failed_job=failed,
            failed_terminal_sha256=file_sha(failed_terminal))))
        with (self.task/'configs/EXECUTION_ORDER.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=['job_key','arm','seed','order']);writer.writeheader()
            for n,row in enumerate(registry,1):
                writer.writerow(dict(job_key=row['job_key'],arm=row['terminal']['arm'],seed=43,order=n))
            writer.writerow(dict(job_key=failed,arm='A0',seed=43,order=4))
        return source,registry
    def test_only_exact_three_successes_are_reused_without_rewrite(self):
        source,registry=self.reused();before=[file_sha(source/row['ledger_relative']/'TERMINAL.json') for row in registry]
        values=verify_reused_successes(self.task)
        self.assertEqual(len(values),3);self.assertTrue(all(not row['recomputed'] for row in values))
        self.assertEqual(before,[file_sha(source/row['ledger_relative']/'TERMINAL.json') for row in registry])
    def test_changed_success_artifact_blocks_reuse(self):
        source,registry=self.reused();(source/registry[0]['run_relative']/'trajectory.txt').write_text('changed')
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_changed_success_terminal_blocks_reuse(self):
        source,registry=self.reused();(source/registry[0]['ledger_relative']/'TERMINAL.json').write_text('{}')
        with self.assertRaises(ValueError):verify_reused_successes(self.task)
    def test_historical_source_symlink_never_reclaimed(self):
        old=self.root/'R3';old.mkdir();(old/'video.npz').write_bytes(b'protected')
        linked=self.task/'runs/43/window/A0/native';linked.parent.mkdir(parents=True)
        try:linked.symlink_to(old,target_is_directory=True)
        except OSError as error:self.skipTest(str(error))
        with self.assertRaises(ValueError):safe_source(self.task,'runs/43/window/A0/native/video.npz')
        self.assertEqual((old/'video.npz').read_bytes(),b'protected')
    def test_incomplete_or_arbitrary_path_never_reclaimed(self):
        for rel in ('../R3/video.npz','configs/weights.pth','fixed_state/snapshots/SYNTHETIC_R4/0.pt.gcz.partial'):
            with self.assertRaises(ValueError):safe_source(self.task,rel)
    @unittest.skipUnless(os.name=='posix','Real Linux FD/mapping/lock contract tested on server CPU')
    def test_complete_verified_current_temporary_is_reclaimed_only_with_receipt(self):
        rel=self.stage['snapshot_relative_root']+'/43/window/local_ba_000000.pt.gcz'
        source=self.task/rel;source.parent.mkdir(parents=True);source.write_bytes(b'synthetic-snapshot')
        request=dict(path=rel,bytes=source.stat().st_size,sha256=file_sha(source),attempt_id='SYNTHETIC_R4',
            local_manifest='D:/aaa/GameCam-VO/server_backups/TASK011E_R4_SYNTHETIC/manifests/a.archive.json',
            local_manifest_sha256='a'*64,local_full_read_verified=True)
        (source.parent/'SNAPSHOT_INDEX.jsonl').write_text(json.dumps(dict(path=source.name,bytes=request['bytes'],sha256=request['sha256'],full_restore_verified=True))+'\n')
        result=reclaim_verified(self.task,request)
        self.assertEqual(result['status'],'ARCHIVED_AND_TEMPORARY_RECLAIMED');self.assertFalse(source.exists())
        self.assertEqual(verify_reference(self.task,request),'VERIFIED_LOCAL_ARCHIVE')
    @unittest.skipUnless(os.name=='posix','Real Linux lock contract tested on server CPU')
    def test_unregistered_current_file_is_preserved(self):
        rel=self.stage['snapshot_relative_root']+'/43/window/local_ba_000000.pt.gcz'
        source=self.task/rel;source.parent.mkdir(parents=True);source.write_bytes(b'keep')
        (source.parent/'SNAPSHOT_INDEX.jsonl').write_text('')
        request=dict(path=rel,bytes=4,sha256=file_sha(source),attempt_id='SYNTHETIC_R4',
            local_manifest='D:/aaa/GameCam-VO/server_backups/TASK011E_R4_SYNTHETIC/a',local_full_read_verified=True)
        with self.assertRaises(ValueError):reclaim_verified(self.task,request)
        self.assertEqual(source.read_bytes(),b'keep')


if __name__=='__main__':unittest.main(verbosity=2)
