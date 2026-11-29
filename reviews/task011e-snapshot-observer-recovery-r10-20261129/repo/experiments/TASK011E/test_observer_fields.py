"""R10 observer isolation and immutable full-buffer snapshot regressions."""
import tempfile
import os
import unittest
from pathlib import Path
import torch
from observer_fields import cpu_shadow_fields
from stream_snapshot_io import state_manifest,compare_manifests,save_snapshot,load_snapshot


def fields():
    slots=torch.tensor([0,2,5],dtype=torch.int64)
    a5=torch.arange(36,dtype=torch.float32).reshape(3,3,4)/40
    valid=torch.ones_like(a5,dtype=torch.bool);valid[:,1,2]=False
    a5[~valid]=0
    a7=torch.where(a5>0,torch.full_like(a5,.5),0.)
    return slots,a5,a7,valid


class ObserverFieldTests(unittest.TestCase):
    def test_selected_values_are_bitwise_unchanged(self):
        args=fields();out=cpu_shadow_fields((8,3,4),*args)
        for source,result in zip(args[1:],out):self.assertTrue(torch.equal(source,result[args[0]]))

    def test_inactive_slots_are_exact_positive_zero(self):
        out=cpu_shadow_fields((500,3,4),*fields())
        active=torch.ones(500,dtype=torch.bool);active[fields()[0]]=False
        for value in out[:2]:self.assertTrue(torch.equal(value[active].view(torch.int32),torch.zeros_like(value[active],dtype=torch.int32)))
        self.assertFalse(out[2][active].any())

    def test_cpu_device_dtype_layout_and_independent_storage(self):
        args=fields();out=cpu_shadow_fields((8,3,4),*args)
        for value,dtype in zip(out,(torch.float32,torch.float32,torch.bool)):
            self.assertEqual(value.device.type,'cpu');self.assertEqual(value.dtype,dtype)
            self.assertEqual(value.shape,(8,3,4));self.assertEqual(value.stride(),(12,4,1));self.assertEqual(value.storage_offset(),0)
        self.assertEqual(len({x.untyped_storage()._cdata for x in out}),3)
        self.assertFalse({x.untyped_storage()._cdata for x in out}&{x.untyped_storage()._cdata for x in args})

    def test_input_storages_and_rng_are_unchanged(self):
        args=fields();before=state_manifest(args);rng=torch.get_rng_state().clone()
        cpu_shadow_fields((8,3,4),*args)
        compare_manifests(before,state_manifest(args));self.assertTrue(torch.equal(rng,torch.get_rng_state()))

    def test_later_source_mutation_cannot_mutate_snapshot(self):
        args=fields();out=cpu_shadow_fields((8,3,4),*args);before=state_manifest(out)
        args[1].fill_(.8);args[2].fill_(.2);args[3].fill_(False)
        compare_manifests(before,state_manifest(out))

    def test_noncontiguous_sources_keep_exact_values(self):
        slots,a5,a7,valid=fields()
        out=cpu_shadow_fields((8,4,3),slots,a5.transpose(1,2),a7.transpose(1,2),valid.transpose(1,2))
        self.assertTrue(torch.equal(out[0][slots],a5.transpose(1,2)))

    def test_full500_slot_compressed_roundtrip_preserves_original_args(self):
        from test_stream_snapshot_io import fixture
        record=fixture();before=state_manifest(record['args'])
        slots=torch.tensor([0,17,31]);a5=torch.full((3,45,80),.3);a7=torch.full_like(a5,.3);valid=torch.ones_like(a5,dtype=torch.bool)
        record['a5'],record['a7'],record['native_valid']=cpu_shadow_fields((500,45,80),slots,a5,a7,valid)
        temp_root=Path(os.environ.get('TASK011E_TEST_TMP','D:/aaa/tmp/gamecam-vo' if os.name=='nt' else '/tmp'))
        temp_root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temp_root) as tmp:
            p=Path(tmp)/'observer.pt.gcz';receipt=save_snapshot(record,p)
            restored=load_snapshot(p,expected=receipt)
        compare_manifests(before,state_manifest(restored['args']))
        compare_manifests(state_manifest(record),state_manifest(restored))

    def test_changed_inactive_storage_is_still_rejected(self):
        out=cpu_shadow_fields((500,3,4),*fields());before=state_manifest(out)
        out[0].view(torch.int32)[108,1,0]=11141290
        with self.assertRaises(ValueError):compare_manifests(before,state_manifest(out))

    def test_duplicate_unsorted_and_out_of_range_slots_stop(self):
        for slots in (torch.tensor([0,0,5]),torch.tensor([2,0,5]),torch.tensor([-1,2,5]),torch.tensor([0,2,500])):
            with self.subTest(slots=slots.tolist()),self.assertRaises(ValueError):cpu_shadow_fields((500,3,4),slots,*fields()[1:])

    def test_invalid_coefficient_and_support_stop(self):
        for value in (float('nan'),-0.1,1.1):
            args=list(fields());args[1][0,0,1]=value
            with self.subTest(value=value),self.assertRaises(ValueError):cpu_shadow_fields((8,3,4),*args)
        args=list(fields());args[2][0,0,0]=.5
        with self.assertRaises(ValueError):cpu_shadow_fields((8,3,4),*args)

    def test_wrong_dtype_and_shape_stop(self):
        args=list(fields());args[1]=args[1].double()
        with self.assertRaises(ValueError):cpu_shadow_fields((8,3,4),*args)
        with self.assertRaises(ValueError):cpu_shadow_fields((8,4,3),*fields())


if __name__=='__main__':unittest.main(verbosity=2)
