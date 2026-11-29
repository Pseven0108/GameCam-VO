"""Immutable CPU-only shadow buffers for the A0 input observer.

These auxiliary fields never enter A0's native BA. Selected values still come
from the unchanged GPU coefficient/mean computation. Assemble unused slots on
the CPU instead of allocating large CUDA scratch buffers just for archiving.
No original BA tensor, storage, view or scalar is cloned, edited or replaced.
"""
def cpu_shadow_fields(shape, slots, source_a5, source_a7, source_valid):
    import torch
    shape=tuple(shape)
    if len(shape)!=3 or any(isinstance(x,bool) or not isinstance(x,int) or x<=0 for x in shape):
        raise ValueError('Invalid observer buffer shape')
    values=(slots,source_a5,source_a7,source_valid)
    if any(not torch.is_tensor(x) or x.device.type!='cpu' for x in values):
        raise ValueError('Observer sources must be already copied to CPU')
    if slots.ndim!=1 or slots.dtype!=torch.int64 or not slots.numel():
        raise ValueError('Exact nonempty source slots required')
    if (slots<0).any() or (slots>=shape[0]).any() or not torch.equal(slots,torch.unique(slots,sorted=True)):
        raise ValueError('Source slots must be unique, ordered and in bounds')
    source_shape=(len(slots),)+shape[1:]
    if any(tuple(x.shape)!=source_shape for x in values[1:]):
        raise ValueError('Source field shapes changed')
    if source_a5.dtype!=torch.float32 or source_a7.dtype!=torch.float32 or source_valid.dtype!=torch.bool:
        raise ValueError('Native FP32/bool observer dtypes required')
    for value in (source_a5,source_a7):
        if not torch.isfinite(value).all() or ((value<0)|(value>1)).any():
            raise ValueError('Invalid observer source coefficient')
        if (value[~source_valid]!=0).any():raise ValueError('Invalid observer support')
    if not torch.equal(source_a5>0,source_a7>0):raise ValueError('A5/A7 source support differs')
    a5=torch.zeros(shape,dtype=torch.float32,device='cpu')
    a7=torch.zeros(shape,dtype=torch.float32,device='cpu')
    valid=torch.zeros(shape,dtype=torch.bool,device='cpu')
    a5.index_copy_(0,slots,source_a5)
    a7.index_copy_(0,slots,source_a7)
    valid.index_copy_(0,slots,source_valid)
    return a5,a7,valid
