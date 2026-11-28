#include <torch/extension.h>
#include <vector>
std::vector<torch::Tensor> geometry_terms_cuda(torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,torch::Tensor,int,int,bool,bool);
PYBIND11_MODULE(TORCH_EXTENSION_NAME,m){m.def("geometry_terms",&geometry_terms_cuda,"Unchanged native fixed-pose geometry");}
