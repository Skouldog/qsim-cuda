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
    ->DenseRange(2, 24)  // change range (10, 14, 18, 22, 24, 26, 28).
    ->UseRealTime()
    ->ArgName("qubits")

    // toDo BM_GPU ghz state
