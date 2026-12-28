#include <cuda_runtime.h>

#include <complex>
#include <cstddef>

#include "cuda_check.hpp"
#include "qsim/gpu/host_pin.hpp"
#include "qsim/precision.hpp"

namespace qsim {
namespace gpu {

HostPin::HostPin(std::complex<Real>* hostAmps, std::size_t numAmps)
    : hostAmps_(hostAmps) {
  CUDA_CHECK(cudaHostRegister(hostAmps_, numAmps * sizeof(std::complex<Real>),
                              cudaHostRegisterDefault));
}

HostPin::~HostPin() { cudaHostUnregister(hostAmps_); }

}  // namespace gpu
}  // namespace qsim
