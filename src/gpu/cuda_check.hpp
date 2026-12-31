#pragma once

#include <cuda_runtime.h>

#include <stdexcept>
#include <string>

#define CUDA_CHECK(ans) qsim::gpu::checkCuda((ans), __FILE__, __LINE__)

namespace qsim {
namespace gpu {
inline void checkCuda(cudaError_t code, const char* file, int line) {
  if (code != cudaSuccess) {
    // Clear the error CUDA has stored, otherwise the next cudaGetLastError()
    // check reports it again for a call that worked.
    cudaGetLastError();
    throw std::runtime_error(std::string("CUDA Error: ") +
                             cudaGetErrorString(code) + " at " + file + ":" +
                             std::to_string(line));
  }
}
}  // namespace gpu
}  // namespace qsim
