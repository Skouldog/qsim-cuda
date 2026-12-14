
#include <complex>
#include <cstddef>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>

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

int main() {
  const int numGates = 10000;
  const unsigned int seed = 42;
  const int qubits = 10;
  const int targetQubitProb = 7;

  qsim::VectorState state(qubits);
  std::mt19937 gen(seed);
  std::uniform_int_distribution<> distribGate(1, 7);
  std::uniform_int_distribution<> distribQubit(0, qubits - 1);
  std::uniform_real_distribution<> distribAngle(0, 2 * std::numbers::pi);

  int randomGate;
  int randomQubit;
  int randomQubit2;

  double randomAngle;

  std::string filesuffix =
      (std::is_same_v<qsim::Real, float>) ? "-float" : "-double";

  std::ofstream outFile(std::filesystem::path(ERROR_BENCH_DIR) /
                        ("probabilities" + filesuffix + ".txt"));

  if (!outFile.is_open()) {
    std::cerr << "Error: Could not open file.\n";
    return 1;
  }

  outFile << "Number of gates: " << numGates << ";"
          << "Target Qubit: " << targetQubitProb << "\n"
          << std::setprecision(17);

  for (int gateCount = 0; gateCount < numGates; gateCount++) {
    randomGate = distribGate(gen);
    switch (randomGate) {
      case 1:
        randomQubit = distribQubit(gen);
        qsim::applySingleQubitGate(state, randomQubit, qsim::gates::h());
        break;
      case 2:
        randomQubit = distribQubit(gen);
        qsim::applySingleQubitGate(state, randomQubit, qsim::gates::x());

        break;
      case 3:
        randomQubit = distribQubit(gen);
        qsim::applySingleQubitGate(state, randomQubit, qsim::gates::s());
        break;
      case 4:
        randomQubit = distribQubit(gen);
        qsim::applySingleQubitGate(state, randomQubit, qsim::gates::z());
        break;
      case 5:
        randomQubit = distribQubit(gen);
        qsim::applySingleQubitGate(state, randomQubit, qsim::gates::t());
        break;
      case 6:
        randomQubit = distribQubit(gen);
        randomAngle = distribAngle(gen);
        qsim::applySingleQubitGate(state, randomQubit,
                                   qsim::gates::rz(randomAngle));

        break;
      case 7:
        randomQubit = distribQubit(gen);
        randomQubit2 = distribQubit(gen);
        while (randomQubit == randomQubit2) {
          randomQubit = distribQubit(gen);
          randomQubit2 = distribQubit(gen);
        }
        qsim::applyCnotGate(state, randomQubit, randomQubit2);
        break;
    }

    outFile << "Gate Number: " << gateCount << ";"
            << getProbability(state, targetQubitProb) << "\n";
  }
  outFile.close();

  return 0;
}
