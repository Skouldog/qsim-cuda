#include <benchmark/benchmark.h>

#include <complex>

#include "qsim/gates.hpp"
#include "qsim/precision.hpp"
#include "qsim/state.hpp"

static void BM_roofline(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));

  qsim::VectorState qState(qubits);
  std::complex<qsim::Real>* amps = qState.data();
  const qsim::Real factor = 1.001;
  const size_t stateSize = qState.getSize();

  for (auto _ : state) {
#pragma omp parallel for if (qState.getQubitSize() >= \
                                 qsim::kMultiThreadThreshold)
    for (size_t index = 0; index < stateSize; index++) {
      amps[index] = amps[index] * factor;
    }
  }
  const size_t nAmps = size_t{1} << qubits;
  state.SetBytesProcessed(state.iterations() * 2 *
                          sizeof(std::complex<qsim::Real>) * nAmps);
  state.SetComplexityN(nAmps);
  state.SetItemsProcessed(state.iterations() * nAmps);
}
BENCHMARK(BM_roofline)
    ->DenseRange(2, 24)
    ->UseRealTime()
    ->ArgName("qubits")
    ->Complexity();
