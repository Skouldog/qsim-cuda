#include <cuda_runtime.h>

#include <complex>
#include <cstddef>

#include "cuda_check.hpp"
#include "qsim/gpu/host_pin.hpp"
#include "qsim/precision.hpp"

namespace qsim {
namespace gpu {

HostPin::HostPin(std::complex<Real>* ptrMem, std::size_t numAmps)
    : ptrMem_(ptrMem) {
  CUDA_CHECK(cudaHostRegister(ptrMem_, numAmps * sizeof(std::complex<Real>),
                              cudaHostRegisterDefault));
}

HostPin::~HostPin() { cudaHostUnregister(ptrMem_); }

}  // namespace gpu
}  // namespace qsim
