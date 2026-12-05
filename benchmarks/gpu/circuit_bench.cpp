#include <benchmark/benchmark.h>

#include <numbers>
#include <random>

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

static qsim::Circuit createRandomCircuit(const int stateQubitSize,
                                         const int numGates,
                                         const unsigned int seed) {
  qsim::Circuit rndCircuit;
  std::mt19937 gen(seed);
  std::uniform_int_distribution<> distribGate(1, 7);
  std::uniform_int_distribution<> distribQubit(0, stateQubitSize - 1);
  std::uniform_real_distribution<> distribAngle(0, 2 * std::numbers::pi);

  int randomGate;
  int randomQubit;
  int randomQubit2;

  double randomAngle;
  for (int gateCount = 0; gateCount < numGates; gateCount++) {
    randomGate = distribGate(gen);
    switch (randomGate) {
      case 1:
        randomQubit = distribQubit(gen);
        rndCircuit.add(qsim::gates::h(), randomQubit);
        break;
      case 2:
        randomQubit = distribQubit(gen);
        rndCircuit.add(qsim::gates::x(), randomQubit);
        break;
      case 3:
        randomQubit = distribQubit(gen);
        rndCircuit.add(qsim::gates::s(), randomQubit);
        break;
      case 4:
        randomQubit = distribQubit(gen);
        rndCircuit.add(qsim::gates::z(), randomQubit);
        break;
      case 5:
        randomQubit = distribQubit(gen);
        rndCircuit.add(qsim::gates::t(), randomQubit);
        break;
      case 6:
        randomQubit = distribQubit(gen);
        randomAngle = distribAngle(gen);
        rndCircuit.add(qsim::gates::rz(randomAngle), randomQubit);
        break;
      case 7:
        randomQubit = distribQubit(gen);
        randomQubit2 = distribQubit(gen);
        while (randomQubit == randomQubit2) {
          randomQubit = distribQubit(gen);
          randomQubit2 = distribQubit(gen);
        }
        rndCircuit.addCnot(randomQubit, randomQubit2);
        break;
    }
  }

  return rndCircuit;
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

static void BM_rndCircuitGpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));
  const int numGates = static_cast<int>(state.range(1));
  const unsigned int seed = static_cast<unsigned int>(state.range(2));

  qsim::VectorState qState(qubits);

  qsim::Circuit rndCircuit = createRandomCircuit(qubits, numGates, seed);

  for (auto _ : state) {
    rndCircuit.runGpu(qState);
  }
}
BENCHMARK(BM_rndCircuitGpu)
    ->Args({10, 100, 42})
    ->Args({14, 100, 42})
    ->Args({18, 100, 42})
    ->Args({22, 100, 42})
    ->Args({24, 100, 42})
    ->Args({26, 100, 42})
    ->Args({28, 100, 42})
    ->UseRealTime()
    ->ArgNames({"qubits", "numGates", "seed"})
    ->MinWarmUpTime(2);

static void BM_rndCircuitCpu(benchmark::State& state) {
  const int qubits = static_cast<int>(state.range(0));
  const int numGates = static_cast<int>(state.range(1));
  const unsigned int seed = static_cast<unsigned int>(state.range(2));

  qsim::VectorState qState(qubits);

  qsim::Circuit rndCircuit = createRandomCircuit(qubits, numGates, seed);

  for (auto _ : state) {
    rndCircuit.run(qState);
  }
}
BENCHMARK(BM_rndCircuitCpu)
    ->Args({10, 100, 42})
    ->Args({14, 100, 42})
    ->Args({18, 100, 42})
    ->Args({22, 100, 42})
    ->Args({24, 100, 42})
    ->Args({26, 100, 42})
    ->Args({28, 100, 42})
    ->UseRealTime()
    ->ArgNames({"qubits", "numGates", "seed"})
    ->MinWarmUpTime(2);

// toDo rest benches, real bench target and proper time extraction
