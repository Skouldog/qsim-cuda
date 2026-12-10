#pragma once
#include <complex>
#include <cstddef>
#include <vector>

#include "qsim/precision.hpp"

namespace qsim {

class VectorState {
 public:
  VectorState(std::size_t sizeQubits);
  double getProbabilityOfIndex(std::size_t index) const;
  std::complex<Real> getAmplitudeOfIndex(std::size_t index) const;
  void setAmplitudeOfIndex(std::size_t index, std::complex<Real> amp);
  double getNorm() const;
  void restoreNorm();
  std::size_t sample(unsigned int seed) const;
  std::size_t sample() const;

  std::complex<Real>* data() { return amplitudes.data(); }

  std::size_t getSize() const { return amplitudes.size(); }
  std::size_t getQubitSize() const;

 private:
  std::vector<std::complex<Real>> amplitudes;
};
}  // namespace qsim
