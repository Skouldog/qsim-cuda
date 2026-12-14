
#include <complex>
#include <cstddef>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>

#ifdef QSIM_USE_CUDA
#include "qsim/gpu/device_buffer.hpp"
#include "qsim/gpu/gates.hpp"
#endif

#include "qsim/gates.hpp"
#include "qsim/precision.hpp"
#include "qsim/state.hpp"

static double getProbability(const qsim::VectorState& state, int targetQubit) {
  double prob = 0;

  std::size_t ampNum = state.getSize();

  for (std::size_t index = 0; index < ampNum; index++) {
    if ((index & (std::size_t{1} << targetQubit)) != 0) {
      prob += state.getProbabilityOfIndex(index);
    }
  }
  return prob;
}

struct Gate {
  int controlQubit = -1;
  int targetQubit = -1;
  qsim::Matrix2 matrix;
  bool isCNOT = false;
};

static std::vector<Gate> createRandomGates(int qubits, int numGates,
                                           unsigned int seed) {
  std::vector<Gate> gates;
  std::mt19937 gen(seed);
  std::uniform_int_distribution<> distribGate(1, 7);
  std::uniform_int_distribution<> distribQubit(0, qubits - 1);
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
        gates.push_back({-1, randomQubit, qsim::gates::h(), false});
        break;
      case 2:
        randomQubit = distribQubit(gen);
        gates.push_back({-1, randomQubit, qsim::gates::x(), false});
        break;
      case 3:
        randomQubit = distribQubit(gen);
        gates.push_back({-1, randomQubit, qsim::gates::s(), false});
        break;
      case 4:
        randomQubit = distribQubit(gen);
        gates.push_back({-1, randomQubit, qsim::gates::z(), false});
        break;
      case 5:
        randomQubit = distribQubit(gen);
        gates.push_back({-1, randomQubit, qsim::gates::t(), false});
        break;
      case 6:
        randomQubit = distribQubit(gen);
        randomAngle = distribAngle(gen);
        gates.push_back({-1, randomQubit, qsim::gates::rz(randomAngle), false});

        break;
      case 7:
        randomQubit = distribQubit(gen);
        randomQubit2 = distribQubit(gen);
        while (randomQubit == randomQubit2) {
          randomQubit = distribQubit(gen);
          randomQubit2 = distribQubit(gen);
        }
        gates.push_back({randomQubit, randomQubit2, {}, true});
        break;
    }
  }

  return gates;
}

#ifdef QSIM_USE_CUDA
static void runGpu(const std::vector<Gate>& gates, const int stateSize,
                   std::ofstream& outFile, const int targetQubitProb) {
  qsim::VectorState state(stateSize);

  qsim::gpu::DeviceBuffer d_buffer = qsim::gpu::upload(state);

  for (std::size_t index = 0; index < gates.size(); ++index) {
    const Gate& gate = gates[index];

    if (gate.isCNOT) {
      qsim::gpu::startApplyCnotGate(d_buffer, gate.controlQubit,
                                    gate.targetQubit);
    } else {
      qsim::gpu::startApplySingleQubitGate(d_buffer, gate.targetQubit,
                                           gate.matrix);
    }
    qsim::gpu::download(state, d_buffer);

    outFile << "Gate Number: " << index << ";"
            << getProbability(state, targetQubitProb) << "\n";
  }
}
#endif

static void runCpu(const std::vector<Gate>& gates, const int stateSize,
                   std::ofstream& outFile, const int targetQubitProb) {
  qsim::VectorState state(stateSize);
  for (std::size_t index = 0; index < gates.size(); ++index) {
    const Gate& gate = gates[index];
    if (gate.isCNOT) {
      qsim::applyCnotGate(state, gate.controlQubit, gate.targetQubit);
    } else {
      qsim::applySingleQubitGate(state, gate.targetQubit, gate.matrix);
    }

    outFile << "Gate Number: " << index << ";"
            << getProbability(state, targetQubitProb) << "\n";
  }
}

static std::ofstream createFileStream(const int numGates,
                                      const int targetQubitProb,
                                      const bool isCpu) {
  std::string filesuffix =
      (std::is_same_v<qsim::Real, float>) ? "-float" : "-double";

  if (isCpu)
    filesuffix.append("-cpu");
  else
    filesuffix.append("-gpu");

  std::ofstream outFile(std::filesystem::path(ERROR_BENCH_DIR) /
                        ("probabilities" + filesuffix + ".txt"));

  outFile << "Number of gates: " << numGates << ";"
          << "Target Qubit: " << targetQubitProb << "\n"
          << std::setprecision(17);

  return outFile;
}

int main() {
  const int numGates = 10000;
  const unsigned int seed = 42;
  const int qubits = 10;
  const int targetQubitProb = 7;

  std::vector<Gate> gates = createRandomGates(qubits, numGates, seed);

#ifdef QSIM_USE_CUDA
  std::ofstream outFileGpu = createFileStream(numGates, targetQubitProb, false);
  if (!outFileGpu.is_open()) {
    std::cerr << "Error: Could not open file.\n";
    return 1;
  }

  runGpu(gates, qubits, outFileGpu, targetQubitProb);
#endif
  std::ofstream outFile = createFileStream(numGates, targetQubitProb, true);

  if (!outFile.is_open()) {
    std::cerr << "Error: Could not open file.\n";
    return 1;
  }

  runCpu(gates, qubits, outFile, targetQubitProb);

  outFile.close();

  return 0;
}
