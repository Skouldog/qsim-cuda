#include <benchmark/benchmark.h>

#include <complex>

#include "qsim/gpu/device_buffer.hpp"
#include "qsim/gpu/gates.hpp"
#include "qsim/gpu/host_pin.hpp"
#include "qsim/precision.hpp"
#include "qsim/state.hpp"

static void BM_transferGpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));
  qsim::VectorState qState(qubits);

  for (auto _ : state) {
    qsim::gpu::DeviceBuffer d_buffer = qsim::gpu::upload(qState);
    qsim::gpu::download(qState, d_buffer);
  }

  state.SetBytesProcessed(state.iterations() * qState.getSize() *
                          sizeof(std::complex<qsim::Real>) * 2);
}
BENCHMARK(BM_transferGpu)
    ->Arg(10)
    ->Arg(14)
    ->Arg(18)
    ->Arg(22)
    ->Arg(24)
    ->Arg(26)
    ->Arg(28)
    ->UseRealTime()
    ->ArgName("qubits");

static void BM_transferPinnedGpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));
  qsim::VectorState qState(qubits);

  for (auto _ : state) {
    qsim::gpu::HostPin pinGuard(qState.data(), qState.getSize());
    qsim::gpu::DeviceBuffer d_buffer = qsim::gpu::upload(qState);
    qsim::gpu::download(qState, d_buffer);
  }

  state.SetBytesProcessed(state.iterations() * qState.getSize() *
                          sizeof(std::complex<qsim::Real>) * 2);
}
BENCHMARK(BM_transferPinnedGpu)
    ->Arg(10)
    ->Arg(14)
    ->Arg(18)
    ->Arg(22)
    ->Arg(24)
    ->Arg(26)
    ->Arg(28)
    ->UseRealTime()
    ->ArgName("qubits");
