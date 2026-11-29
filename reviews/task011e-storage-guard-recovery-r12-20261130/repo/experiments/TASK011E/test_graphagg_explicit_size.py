"""R9's allocation fix must preserve math and reject invalid inverse maps."""
import unittest
import torch
from graphagg_observer import GraphAggInputGuardError,make_scatter_mean_observer
from test_graphagg_observer import fake_scatter_mean


class ExplicitSizeTests(unittest.TestCase):
    def setUp(self):
        self.events=[];self.seen={}
        def record(src,index,*args,**kwargs):
            self.seen.update(src=src,index=index,args=args,kwargs=kwargs)
            return fake_scatter_mean(src,index,*args,**kwargs)
        self.wrapped=make_scatter_mean_observer(record,self.events.append,pin_output_dim_size=True)
        self.src=torch.arange(24,dtype=torch.float32).reshape(1,4,2,3)
        self.index=torch.tensor([0,1,1,2],dtype=torch.long)

    def test_same_tensors_same_result_explicit_minimal_dimension(self):
        expected=fake_scatter_mean(self.src,self.index,dim=1)
        result=self.wrapped(self.src,self.index,dim=1)
        self.assertTrue(torch.equal(expected,result))
        self.assertIs(self.seen['src'],self.src);self.assertIs(self.seen['index'],self.index)
        self.assertEqual(self.seen['kwargs'],dict(dim=1,dim_size=3))
        self.assertTrue(self.events[-1]['index_unchanged'])

    def test_positional_arguments_preserved_without_duplicate_keyword(self):
        result=self.wrapped(self.src,self.index,1,None,None)
        self.assertEqual(self.seen['args'],(1,None,3));self.assertEqual(self.seen['kwargs'],{})
        self.assertTrue(torch.equal(result,fake_scatter_mean(self.src,self.index,1)))

    def test_existing_correct_dim_size(self):
        self.assertEqual(self.wrapped(self.src,self.index,dim=1,dim_size=3).shape[1],3)

    def test_nonminimal_explicit_size_is_not_silently_changed(self):
        with self.assertRaises(GraphAggInputGuardError):self.wrapped(self.src,self.index,dim=1,dim_size=4)
        self.assertEqual(self.seen,{})

    def test_out_is_not_silently_replaced(self):
        with self.assertRaises(GraphAggInputGuardError):
            self.wrapped(self.src,self.index,dim=1,out=torch.zeros(1,3,2,3))
        self.assertEqual(self.seen,{})

    def test_float_indices_cannot_be_coerced_to_valid_labels(self):
        with self.assertRaises(GraphAggInputGuardError):self.wrapped(self.src,self.index.float(),dim=1)

    def test_negative_index_is_not_clipped(self):
        with self.assertRaises(GraphAggInputGuardError):
            self.wrapped(self.src,torch.tensor([0,-1,1,2]),dim=1)

    def test_huge_index_is_not_clipped_or_allocated(self):
        with self.assertRaises(GraphAggInputGuardError):
            self.wrapped(self.src,torch.tensor([0,1,1,10000000]),dim=1)
        self.assertEqual(self.seen,{})

    def test_empty_case_has_native_zero_groups(self):
        result=self.wrapped(self.src[:,:0],self.index[:0],dim=1)
        self.assertEqual(tuple(result.shape),(1,0,2,3))

    def test_changed_index_during_scatter_stops(self):
        def mutate(src,index,**kwargs):
            value=fake_scatter_mean(src,index,**kwargs);index[0]=1;return value
        wrapped=make_scatter_mean_observer(mutate,self.events.append,pin_output_dim_size=True)
        with self.assertRaisesRegex(GraphAggInputGuardError,'changed during'):
            wrapped(self.src,self.index.clone(),dim=1)

    def test_wrong_native_output_shape_stops(self):
        wrapped=make_scatter_mean_observer(lambda src,index,**kw:src,self.events.append,pin_output_dim_size=True)
        with self.assertRaisesRegex(GraphAggInputGuardError,'shape/dtype/device'):
            wrapped(self.src,self.index,dim=1)

if __name__=='__main__':unittest.main(verbosity=2)
