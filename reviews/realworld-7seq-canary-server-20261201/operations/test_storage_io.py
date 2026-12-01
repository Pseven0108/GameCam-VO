"""CPU-only storage admission and exact-value round-trip checks."""
import io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'runtime'))
from storage_io import save_video_npz,sha_array,lzma_npz


class StorageTests(unittest.TestCase):
    def test_lossless_arrays_and_metadata(self):
        x=np.arange(4096,dtype=np.float32).reshape(64,64)[::2,::2]
        y=np.array([np.nan,np.inf,-np.inf,-0.,0.],dtype=np.float64)
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz'
            receipt=save_video_npz(p,images=np.zeros((4,3,36,48),np.uint8),x=x,y=y)
            self.assertTrue(receipt['roundtrip_pass'])
            self.assertEqual(receipt['file_bytes'],receipt['compressed_bytes'])
            with np.load(p,allow_pickle=False) as z:
                self.assertEqual(sha_array(x),sha_array(z['x']))
                self.assertEqual(sha_array(y),sha_array(z['y']))
            with zipfile.ZipFile(p) as z:self.assertIsNone(z.testzip())
    def test_exact_compressed_size_not_logical_size(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz'
            r=save_video_npz(p,zeros=np.zeros(4_000_000,np.float32),floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=100_000))
            self.assertGreater(r['logical_bytes'],100_000)
            self.assertLess(r['compressed_bytes']+110,100_000)
    def test_low_disk_blocks_before_output(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz'
            with self.assertRaisesRegex(RuntimeError,'actual compressed'):
                save_video_npz(p,x=np.arange(256),floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=110))
            self.assertFalse(p.exists())
            self.assertTrue(p.with_suffix('.storage.blocked.json').exists())
    def test_write_race_stops_without_breaching_floor(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';calls=[]
            def disk(_):
                calls.append(1)
                return SimpleNamespace(free=1_000_000 if len(calls)==1 else 110)
            with self.assertRaisesRegex(RuntimeError,'disk changed'):
                save_video_npz(p,x=np.arange(256),floor=100,margin=10,disk_usage=disk)
            self.assertEqual(p.stat().st_size,0)
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';p.write_bytes(b'protected')
            with self.assertRaises(FileExistsError):save_video_npz(p,x=np.arange(4))
            self.assertEqual(p.read_bytes(),b'protected')
    def test_no_object_pickle(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            with self.assertRaises(TypeError):save_video_npz(Path(d)/'video.npz',x=np.array([None],dtype=object))
    def test_native_scale_metadata_append_preserves_existing_members(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';x=np.arange(128,dtype=np.float32)
            save_video_npz(p,x=x)
            before=p.read_bytes()
            with zipfile.ZipFile(p) as z:old_payload=before[:z.start_dir]
            r=save_video_npz(p,x=x,scale=np.array(1.25))
            with np.load(p) as z:
                np.testing.assert_array_equal(z['x'],x)
                self.assertEqual(z['scale'],1.25)
            self.assertTrue(r['native_scale_metadata_appended'])
            self.assertEqual(p.read_bytes()[:len(old_payload)],old_payload)
    def test_metadata_append_rejects_changed_pose_array(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';save_video_npz(p,poses=np.arange(16))
            before=p.read_bytes()
            with self.assertRaises(FileExistsError):save_video_npz(p,poses=np.arange(16)+1,scale=np.array(1.25))
            self.assertEqual(p.read_bytes(),before)
    def test_stronger_standard_codec_only_when_default_would_not_fit(self):
        x=np.linspace(0,1,100_000,dtype=np.float32)
        payload=lzma_npz({'x':x});small=payload.tell();payload.close()
        normal=io.BytesIO();np.savez_compressed(normal,x=x)
        self.assertLess(small+1024,normal.tell())
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';free=100+10+small+1024
            r=save_video_npz(p,x=x,floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=free))
            self.assertEqual(r['codec'],'standard_npz_zip_lzma')
            self.assertEqual(len(r['attempted_compressions']),2)
            self.assertTrue(r['roundtrip_pass'])
            with np.load(p,allow_pickle=False) as z:self.assertEqual(sha_array(z['x']),sha_array(x))
    def test_mixed_codec_native_scale_append_preserves_data(self):
        x=np.linspace(0,1,100_000,dtype=np.float32)
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d)/'video.npz';payload=lzma_npz({'x':x});free=payload.tell()+1024+110;payload.close()
            save_video_npz(p,x=x,floor=100,margin=10,disk_usage=lambda _:SimpleNamespace(free=free))
            before=p.read_bytes()
            with zipfile.ZipFile(p) as z:old_payload=before[:z.start_dir]
            r=save_video_npz(p,x=x,scale=np.array(1.25))
            self.assertTrue(r['native_scale_metadata_appended'])
            self.assertEqual(p.read_bytes()[:len(old_payload)],old_payload)
            with np.load(p,allow_pickle=False) as z:
                self.assertEqual(sha_array(z['x']),sha_array(x));self.assertEqual(z['scale'],1.25)


if __name__=='__main__':unittest.main(verbosity=2)
