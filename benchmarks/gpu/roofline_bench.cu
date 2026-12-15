#include <benchmark/benchmark.h>
#include <cuda_runtime.h>

#include <complex>
#include <cuda/cmath>
#include <cuda/std/complex>

#include "cuda_check.hpp"
#include "qsim/gpu/device_buffer.hpp"
#include "qsim/precision.hpp"

#ifndef QSIM_GPU_BLOCK_SIZE
#define QSIM_GPU_BLOCK_SIZE 64
#endif
constexpr unsigned int kThreads = QSIM_GPU_BLOCK_SIZE;
static_assert(kThreads % 32 == 0 && kThreads > 0 && kThreads <= 1024,
              "Thread count not valid: must be divisible by 32, between 32 and "
              "1024 (inclusive)");

__global__ void rooflineKernel(cuda::std::complex<qsim::Real>* d_data,
                               const std::size_t numAmps) {
  const unsigned int workerId = threadIdx.x + blockDim.x * blockIdx.x;

  if (workerId < numAmps) {
    d_data[workerId] *= 1.1;
  }
}

static void BM_rooflineGpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));
  const std::size_t numAmps = std::size_t{1} << qubits;
  const unsigned int blocks =
      cuda::ceil_div(numAmps, static_cast<std::size_t>(kThreads));

  qsim::gpu::DeviceBuffer d_buffer(numAmps);

  CUDA_CHECK(cudaMemset(d_buffer.data(), 0, d_buffer.getSizeBytes()));

  for (auto _ : state) {
    rooflineKernel<<<blocks, kThreads>>>(
        reinterpret_cast<cuda::std::complex<qsim::Real>*>(d_buffer.data()),
        numAmps);

    CUDA_CHECK(cudaDeviceSynchronize());
  }

  CUDA_CHECK(cudaGetLastError());

  state.SetBytesProcessed(state.iterations() * 2 * numAmps *
                          sizeof(std::complex<qsim::Real>));
}
BENCHMARK(BM_rooflineGpu)
    ->Arg(10)
    ->Arg(14)
    ->Arg(18)
    ->Arg(22)
    ->Arg(24)
    ->Arg(26)
    ->Arg(28)
    ->UseRealTime()
    ->ArgName("qubits");
