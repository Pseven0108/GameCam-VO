"""Separate read-only geometry exporter, never replacing any installed BA module."""
import pathlib,re,json,hashlib
from runtime_local import ROOT,TASK,OLD,sha,write
import torch
from torch.utils.cpp_extension import load
native=ROOT/'toolchain/geometry_source';native.mkdir(exist_ok=False)
original=ROOT.parent/'GameCam-VO-DROID-SPLAT-CANDIDATE/candidate/native/droid_kernels.cu'
text=original.read_text()
text=re.sub(r'AT_DISPATCH_FLOATING_TYPES\((\w+)\.type\(\)',r'AT_DISPATCH_FLOATING_TYPES(\1.scalar_type()',text)
text=re.sub(r'AT_DISPATCH_FLOATING_TYPES_AND_HALF\((\w+)\.type\(\)',r'AT_DISPATCH_FLOATING_TYPES_AND_HALF(\1.scalar_type()',text)
extra=r'''
// Diagnostic export: the projective kernel and its arithmetic above are unchanged.
std::vector<torch::Tensor> geometry_terms_cuda(
    torch::Tensor poses, torch::Tensor disps, torch::Tensor intrinsics,
    torch::Tensor targets, torch::Tensor weights, torch::Tensor uncertainties,
    torch::Tensor ii, torch::Tensor jj, int t0, int t1,
    bool enable_udba, bool enable_bidirectional_uncer) {
  for (auto x : {poses, disps, intrinsics, targets, weights, uncertainties}) {
    TORCH_CHECK(x.is_cuda() && x.is_contiguous() && x.scalar_type()==torch::kFloat32,
                "Expected contiguous CUDA float32 input");
  }
  TORCH_CHECK(ii.is_cuda() && jj.is_cuda() && ii.is_contiguous() && jj.is_contiguous()
              && ii.scalar_type()==torch::kInt64 && jj.scalar_type()==torch::kInt64,
              "Expected contiguous CUDA int64 graph");
  TORCH_CHECK(ii.numel()>0 && ii.numel()==jj.numel(), "Empty/mismatched graph");
  auto opts=poses.options();int num=ii.numel(),ht=disps.size(1),wd=disps.size(2);
  auto Hs=torch::zeros({4,num,6,6},opts), vs=torch::zeros({2,num,6},opts);
  auto Eii=torch::zeros({num,6,ht*wd},opts), Eij=torch::zeros_like(Eii);
  auto Cii=torch::zeros({num,ht*wd},opts), wi=torch::zeros_like(Cii);
  projective_transform_kernel<<<num,THREADS>>>(
      targets.packed_accessor32<float,4,torch::RestrictPtrTraits>(),
      weights.packed_accessor32<float,4,torch::RestrictPtrTraits>(),
      uncertainties.packed_accessor32<float,3,torch::RestrictPtrTraits>(),
      poses.packed_accessor32<float,2,torch::RestrictPtrTraits>(),
      disps.packed_accessor32<float,3,torch::RestrictPtrTraits>(),
      intrinsics.packed_accessor32<float,1,torch::RestrictPtrTraits>(),
      ii.packed_accessor32<long,1,torch::RestrictPtrTraits>(),
      jj.packed_accessor32<long,1,torch::RestrictPtrTraits>(),
      Hs.packed_accessor32<float,4,torch::RestrictPtrTraits>(),
      vs.packed_accessor32<float,3,torch::RestrictPtrTraits>(),
      Eii.packed_accessor32<float,3,torch::RestrictPtrTraits>(),
      Eij.packed_accessor32<float,3,torch::RestrictPtrTraits>(),
      Cii.packed_accessor32<float,2,torch::RestrictPtrTraits>(),
      wi.packed_accessor32<float,2,torch::RestrictPtrTraits>(),
      enable_udba,enable_bidirectional_uncer);
  auto ts=torch::arange(t0,t1,ii.options());
  auto kx=std::get<0>(torch::_unique(torch::cat({ts,ii}),true,true));
  return {accum_cuda(Cii,ii,kx),accum_cuda(wi,ii,kx),kx,Cii,wi};
}
'''
(native/'geometry.cu').write_text(text+extra)
(native/'bindings.cpp').write_text('''#include <torch/extension.h>
#include <vector>
std::vector<torch::Tensor> geometry_terms_cuda(torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,int,int,bool,bool);
PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("geometry_terms",&geometry_terms_cuda,"Unchanged native fixed-pose geometry");}
''')
build=ROOT/'toolchain/build/geometry_sm120_001';build.mkdir(parents=True,exist_ok=False)
includes=[str(OLD/'thirdparty/lietorch/eigen')]+[str(p) for p in pathlib.Path(torch.__file__).parents[1].glob('nvidia/*/include')]
m=load(name='local_module_geometry_c3414af6',build_directory=str(build),sources=[str(native/'bindings.cpp'),str(native/'geometry.cu')],
    extra_include_paths=includes,extra_cflags=['-O3'],extra_cuda_cflags=['-O3'],verbose=True)
write(TASK/'reports/GEOMETRY_BUILD.json',dict(original_source_sha256=sha(original),module_sha256=sha(m.__file__),
    torch=torch.__version__,cuda=torch.version.cuda,installed_module_replaced=False,
    projective_kernel_body_changed=False,only_added_readonly_export=True,precision='native float32'))
print('GEOMETRY_BUILD_COMPLETE',flush=True)
