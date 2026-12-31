#include <bitset>
#include <cstddef>
#include <iostream>
#include <vector>

#include "qsim/circuit.hpp"
#include "qsim/gates.hpp"
#include "qsim/state.hpp"

int main() {
  const int qubits = 3;
  const int samples = 10000;
  qsim::Circuit circuit;
  qsim::VectorState state(qubits);
  std::vector<int> counts(state.getSize());

  circuit.add(qsim::gates::h(), 0);
  for (int i = 0; i < qubits - 1; i++) {
    circuit.addCnot(i, i + 1);
  }

  circuit.run(state);

  for (int i = 0; i < samples; ++i) {
    counts[state.sample()]++;
  }

  std::cout << "GHZ state on " << qubits << " qubits, " << samples << " samples"
            << "\n";
  for (std::size_t index = 0; index < counts.size(); ++index) {
    if (counts[index] != 0) {
      std::cout << std::bitset<qubits>(index) << ": " << counts[index] << "\n";
    }
  }

  return 0;
}
