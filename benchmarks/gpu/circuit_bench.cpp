#include <benchmark/benchmark.h>

#include "qsim/circuit.hpp"
#include "qsim/gates.hpp"
#include "qsim/state.hpp"

static qsim::Circuit createGhzCircuit(const int stateQubitSize) {
  qsim::Circuit ghzCircuit;
  ghzCircuit.add(qsim::gates::h(), 0);
  for (int gates = 0; gates < stateQubitSize - 1; gates++) {
    ghzCircuit.addCnot(gates, gates + 1);
  }
  return ghzCircuit;
}

static void BM_ghzStateCpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));

  qsim::VectorState qState(qubits);

  qsim::Circuit ghzCircuit = createGhzCircuit(qubits);

  for (auto _ : state) {
    ghzCircuit.run(qState);
  }
}
BENCHMARK(BM_ghzStateCpu)
    ->Arg(10)
    ->Arg(14)
    ->Arg(18)
    ->Arg(22)
    ->Arg(24)
    ->Arg(26)
    ->Arg(28)
    ->UseRealTime()
    ->ArgName("qubits")
    ->MinWarmUpTime(2);

static void BM_ghzStateGpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));

  qsim::VectorState qState(qubits);

  qsim::Circuit ghzCircuit = createGhzCircuit(qubits);

  for (auto _ : state) {
    ghzCircuit.runGpu(qState);
  }
}
BENCHMARK(BM_ghzStateGpu)
    ->Arg(10)
    ->Arg(14)
    ->Arg(18)
    ->Arg(22)
    ->Arg(24)
    ->Arg(26)
    ->Arg(28)
    ->UseRealTime()
    ->ArgName("qubits")
    ->MinWarmUpTime(2);
