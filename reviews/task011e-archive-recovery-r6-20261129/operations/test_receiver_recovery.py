"""Synthetic tests for memory-failure isolation and independent heartbeat."""
import hashlib,json,os,pathlib,tempfile,unittest
from unittest.mock import patch
import psutil
import archive_worker,heartbeat
from archive_store import store_file
class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
        self.item=dict(path='runs/43/window/A0/native/video.npz',bytes=3,sha256=hashlib.sha256(b'abc').hexdigest(),kind='native_video')
        self.key=hashlib.sha256(self.item['path'].encode()).hexdigest()
        self.target=dict(local_archive=str(self.root),remote_task='/never/contacted',attempt_id='synthetic',receiver_id='independent')
    def tearDown(self):self.tmp.cleanup()
    def test_memory_failure_never_acknowledges_or_deletes_partial(self):
        p=self.root/'transfer_tmp'/(self.key+'.download.partial');p.parent.mkdir();p.write_bytes(b'abc')
        with patch.object(archive_worker,'store_file',side_effect=MemoryError('synthetic pressure')),patch.object(archive_worker,'remote') as call:
            with self.assertRaises(MemoryError):archive_worker.execute(self.target,self.item,self.root/'receipt.json')
            call.assert_not_called()
        self.assertEqual(p.read_bytes(),b'abc')
    def test_corrupted_existing_object_never_acknowledged(self):
        source=self.root/'value';source.write_bytes(b'abc')
        m=store_file(source,self.root,self.item['path'],self.item['sha256'],3)
        value=json.loads(m.read_text());h=value['segments'][0]['sha256'];p=self.root/'objects'/h[:2]/(h+'.bin');p.write_bytes(b'bad')
        with patch.object(archive_worker,'remote') as call:
            with self.assertRaises(ValueError):archive_worker.execute(self.target,self.item,self.root/'receipt.json')
            call.assert_not_called()
    def test_heartbeat_code_compiles_and_updates_independently(self):
        calls=[]
        def fake(code,**kw):
            compile(code,'remote-heartbeat','exec');self.assertIn("'ARCHIVE_RECEIVER.'",code);calls.append(code)
            return json.dumps(dict(when_unix=len(calls),attempt_id='synthetic')).encode()
        with patch.object(heartbeat,'remote',side_effect=fake),patch.object(heartbeat.psutil,'pid_exists',side_effect=[True,True,False]),patch.object(heartbeat.time,'sleep'):
            heartbeat.main(self.target,os.getpid(),psutil.Process().create_time(),self.root)
        self.assertEqual(len(calls),2);self.assertEqual(json.loads((self.root/'HEARTBEAT.json').read_text())['when_unix'],2)
    def test_receiver_does_not_import_torch(self):
        self.assertNotIn('torch',__import__('sys').modules)
if __name__=='__main__':unittest.main(verbosity=2)
