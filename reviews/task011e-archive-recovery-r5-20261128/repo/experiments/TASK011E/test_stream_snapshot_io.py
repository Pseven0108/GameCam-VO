"""CPU-only serialization, layout, integrity, boundary and resume regressions."""
import hashlib
import io
import json
import os
from pathlib import Path
import random
import tempfile
import unittest
import numpy as np
import torch
from stream_snapshot_io import (BLOCK_SIZE,MINIMUM_FREE,FOOTER,MAGIC,StreamWriter,
    StreamReader,SpaceFloorError,compare_manifests,file_sha,load_snapshot,
    save_snapshot,state_manifest)


def fixture():
    storage=torch.arange(2048,dtype=torch.float32)
    matrix=storage.reshape(32,64)
    alias=matrix[2:19:2,5:49:3]
    args=[matrix,alias,storage[11:197:2],torch.zeros(4,9),torch.ones(2,3),
          torch.full((2,3),.5),torch.zeros(3),torch.arange(3),torch.zeros(4,8),
          torch.ones(4),torch.tensor([.001]),torch.tensor([0,1],dtype=torch.int64),
          torch.tensor([1,2],dtype=torch.int64)]
    args.extend([0,3,2,.0001,.1,1.,1.,.01,.001,.01,False,False,True,True,True,False,False])
    assert len(args)==30
    return dict(sequence='SYNTHETIC_ONLY',seed=43,call=0,phase='FRONTEND_MAIN_LOOP_LOCAL_BA',
        args=tuple(args),a5=matrix,a7=alias,native_valid=torch.ones(4,9,dtype=torch.bool),
        rng=dict(python=random.getstate(),numpy=np.random.get_state()[1].tolist(),
                 torch_cpu=torch.get_rng_state(),torch_cuda=[]),
        synthetic=True,complete_native_signature=30,attempt_id='CPU_R4_FIXTURE')


class StreamTests(unittest.TestCase):
    def setUp(self):
        root=Path(os.environ.get('TASK011E_TEST_TMP','D:/aaa/tmp/gamecam-vo' if os.name=='nt' else '/tmp'))
        root.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='task011e-r4-',dir=root)
        self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def save(self,value):
        path=self.root/'snapshot.pt.gcz';receipt=save_snapshot(value,path);return path,receipt
    def test_30_input_complete_roundtrip(self):
        original=fixture();before=state_manifest(original);path,receipt=self.save(original)
        restored=load_snapshot(path,expected=receipt)
        compare_manifests(before,state_manifest(restored));self.assertEqual(len(restored['args']),30)
    def test_alias_offset_noncontiguous_stride(self):
        original=fixture();path,receipt=self.save(original);value=load_snapshot(path,expected=receipt)
        self.assertEqual(value['args'][0].untyped_storage()._cdata,value['args'][1].untyped_storage()._cdata)
        self.assertEqual(value['a5'].untyped_storage()._cdata,value['a7'].untyped_storage()._cdata)
        self.assertEqual(value['args'][1].stride(),original['args'][1].stride())
        self.assertEqual(value['args'][1].storage_offset(),original['args'][1].storage_offset())
    def test_all_native_dtypes_and_empty_tensor(self):
        dtypes=(torch.float16,torch.bfloat16,torch.float32,torch.float64,torch.int64,torch.int32,torch.uint8,torch.bool)
        original={str(dtype):torch.ones(3,5,dtype=dtype) for dtype in dtypes}
        original['empty']=torch.empty(0,dtype=torch.float64)
        path,receipt=self.save(original);restored=load_snapshot(path,expected=receipt)
        compare_manifests(state_manifest(original),state_manifest(restored))
    def test_observer_does_not_change_RNG_or_initialize_CUDA(self):
        value=fixture();py=random.getstate();npstate=np.random.get_state();cpu=torch.get_rng_state().clone()
        initialized=torch.cuda.is_initialized();path,receipt=self.save(value);load_snapshot(path,expected=receipt)
        self.assertEqual(py,random.getstate());self.assertTrue(np.array_equal(npstate[1],np.random.get_state()[1]))
        self.assertTrue(torch.equal(cpu,torch.get_rng_state()));self.assertEqual(torch.cuda.is_initialized(),initialized)
    def test_source_values_and_unused_storage_unchanged(self):
        value=fixture();before=state_manifest(value);self.save(value);compare_manifests(before,state_manifest(value))
    def test_negative_zero_scalar_bits_and_nested_types(self):
        value=dict(x=-0.0,y=0.0,z=(None,True,1,b'\xff',{'a':[1.,2]}))
        path,receipt=self.save(value);out=load_snapshot(path,expected=receipt)
        self.assertEqual(state_manifest(value),state_manifest(out))
    def test_reserved_metadata_codec_key_is_rejected(self):
        with self.assertRaises(ValueError):self.save({'__gamecam_snapshot_bytes_v1__':'collision'})
    def test_per_frame_and_complete_raw_serialization_SHA(self):
        path,receipt=self.save(fixture())
        with StreamReader(path) as reader:
            result=reader.verify_all();raw=reader.read()
        self.assertEqual(receipt['raw_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(receipt['raw_bytes'],len(raw));self.assertEqual(result['raw_sha256'],receipt['raw_sha256'])
    def test_original_torch_load_via_seekable_reader(self):
        path,_=self.save(fixture())
        with StreamReader(path) as reader:value=torch.load(reader,map_location='cpu',weights_only=True)
        self.assertEqual(value['complete_native_signature'],30);self.assertIn('_storage_integrity',value)
    def test_legacy_raw_snapshot_reader_remains_compatible(self):
        value=fixture();path=self.root/'legacy.pt';torch.save(value,path)
        out=load_snapshot(path);compare_manifests(state_manifest(value),state_manifest(out))
    def test_seek_across_blocks_and_readinto(self):
        raw=bytes(range(251))*(2*BLOCK_SIZE//251+51);path=self.root/'bytes.gcz'
        writer=StreamWriter(path);writer.write(raw);writer.finish()
        with StreamReader(path) as reader:
            for offset in (0,BLOCK_SIZE-31,BLOCK_SIZE+8,len(raw)-33):
                reader.seek(offset);self.assertEqual(reader.read(61),raw[offset:offset+61])
            reader.seek(-17,2);buffer=bytearray(17);self.assertEqual(reader.readinto(buffer),17);self.assertEqual(bytes(buffer),raw[-17:])
            reader.seek(len(raw)+10);self.assertEqual(reader.read(7),b'')
    def test_raw_buffer_bounded_no_uncompressed_disk_file(self):
        path,receipt=self.save(dict(big=torch.zeros(3*BLOCK_SIZE,dtype=torch.uint8)))
        self.assertLessEqual(receipt['maximum_raw_buffer_bytes'],BLOCK_SIZE)
        self.assertLess(path.stat().st_size,100000)
        self.assertEqual([p.name for p in self.root.iterdir()],['snapshot.pt.gcz'])
    def test_safety_floor_cannot_be_lowered(self):
        with self.assertRaises(ValueError):StreamWriter(self.root/'low.gcz',minimum_free=MINIMUM_FREE-1)
    def test_no_space_fails_before_header_with_partial_retained(self):
        path=self.root/'failed.gcz.partial'
        with self.assertRaises(SpaceFloorError):StreamWriter(path,space_provider=lambda:MINIMUM_FREE)
        self.assertTrue(path.exists());self.assertEqual(path.stat().st_size,0)
    def test_midstream_space_failure_preserves_partial_and_no_commit_footer(self):
        count=[0]
        def space():count[0]+=1;return MINIMUM_FREE+100*1024**2 if count[0]<7 else MINIMUM_FREE
        path=self.root/'midstream.partial';writer=StreamWriter(path,space_provider=space)
        try:
            with self.assertRaises(SpaceFloorError):
                writer.write(b'a'*(3*BLOCK_SIZE));writer.finish()
        finally:writer.abort()
        self.assertTrue(path.exists())
        with self.assertRaises(ValueError):StreamReader(path)
    def test_incompressible_block_preserves_exact_bytes(self):
        data=os.urandom(BLOCK_SIZE+137);path=self.root/'noise.gcz'
        writer=StreamWriter(path);writer.write(data);writer.finish()
        with StreamReader(path) as reader:self.assertEqual(reader.read(),data)
    def test_duplicate_destination_never_overwrites(self):
        path,receipt=self.save(fixture())
        with self.assertRaises(FileExistsError):save_snapshot(fixture(),path)
        self.assertEqual(file_sha(path),receipt['sha256'])
    def test_compressed_block_corruption_rejected(self):
        path,_=self.save(fixture());raw=bytearray(path.read_bytes());raw[len(MAGIC)+9]^=1;path.write_bytes(raw)
        with StreamReader(path) as reader:
            with self.assertRaises(ValueError):reader.verify_all()
    def test_footer_corruption_rejected(self):
        path,_=self.save(fixture());raw=bytearray(path.read_bytes());raw[-1]^=1;path.write_bytes(raw)
        with self.assertRaises(ValueError):StreamReader(path)
    def test_index_corruption_rejected(self):
        path,_=self.save(fixture());raw=bytearray(path.read_bytes());raw[-FOOTER.size-10]^=1;path.write_bytes(raw)
        with self.assertRaises(ValueError):StreamReader(path)
    def test_truncation_rejected(self):
        path,_=self.save(fixture());raw=path.read_bytes();path.write_bytes(raw[:-20])
        with self.assertRaises(ValueError):StreamReader(path)
    def test_registered_file_SHA_mismatch_rejected(self):
        path,receipt=self.save(fixture());receipt['sha256']='0'*64
        with self.assertRaises(ValueError):load_snapshot(path,expected=receipt)
    def test_registered_raw_SHA_mismatch_rejected(self):
        path,receipt=self.save(fixture());receipt['raw_sha256']='0'*64
        with self.assertRaises(ValueError):load_snapshot(path,expected=receipt)
    def test_manifest_detects_changed_unused_storage(self):
        base=torch.arange(100,dtype=torch.float32);value=dict(view=base[2:8]);original=state_manifest(value)
        base[99]+=1
        with self.assertRaises(ValueError):compare_manifests(original,state_manifest(value))
    def test_manifest_detects_changed_alias_graph(self):
        value=fixture();original=state_manifest(value);value['a5']=value['a5'].clone()
        with self.assertRaises(ValueError):compare_manifests(original,state_manifest(value))


if __name__=='__main__':unittest.main(verbosity=2)
