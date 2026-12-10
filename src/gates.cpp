#include "qsim/gates.hpp"

#include <assert.h>

#include <array>
#include <cmath>
#include <complex>
#include <cstddef>
#include <numbers>
#include <utility>

#include "qsim/precision.hpp"
#include "qsim/state.hpp"

// Possible additions:  CZ, SWAP, Toffoli, controlled Rotation CR(θ)

namespace qsim {

namespace gates {
Matrix2 h() {
  const double s = 1.0 / std::sqrt(2.0);
  return {{{{{s, 0}, {s, 0}}}, {{{s, 0}, {-s, 0}}}}};
}

Matrix2 x() { return {{{{{0, 0}, {1, 0}}}, {{{1, 0}, {0, 0}}}}}; }

Matrix2 s() { return {{{{{1, 0}, {0, 0}}}, {{{0, 0}, {0, 1}}}}}; }

Matrix2 z() { return {{{{{1, 0}, {0, 0}}}, {{{0, 0}, {-1, 0}}}}}; }

Matrix2 t() {
  std::complex<double> phase =
      std::polar(1.0, std::numbers::pi / 4.0);  // e^{iπ/4}

  return {
      {{{{1, 0}, {0, 0}}}, {{{0, 0}, static_cast<std::complex<Real>>(phase)}}}};
}

Matrix2 rz(double angle) {
  std::complex<double> diag0 =
      std::polar(1.0, -1.0 * angle / 2);  // e^{-i*angle/2}

  std::complex<double> diag1 =
      std::polar(1.0, 1.0 * angle / 2);  // e^{i*angle/2}

  return {{{{static_cast<std::complex<Real>>(diag0), {0, 0}}},
           {{{0, 0}, static_cast<std::complex<Real>>(diag1)}}}};
}

}  // namespace gates

/**
 *@brief applies 2x2 Matrix to Qubit
 *@param State Vector by reference, chosen qubit and 2x2 matrix to be
 * calculated with
 *@return none, the State gets manipulated in place
 */
void applySingleQubitGate(qsim::VectorState& state, int qubit,
                          const Matrix2& matrix) {
  std::complex<Real>* ptrAmps = state.data();

#pragma omp parallel for if (state.getQubitSize() >= kMultiThreadThreshold)
  for (std::size_t pairNumber = 0; pairNumber < state.getSize() / 2;
       pairNumber++) {
    std::pair<std::size_t, std::size_t> pairIndices =
        qsim::detail::getPairIndices(pairNumber, qubit);

    std::pair<std::complex<Real>, std::complex<Real>> pairAmplitudes;

    // Get Amplitudes from state
    pairAmplitudes.first = ptrAmps[pairIndices.first];
    pairAmplitudes.second = ptrAmps[pairIndices.second];

    pairAmplitudes = qsim::detail::calculateAmplitudes(matrix, pairAmplitudes);

    // write back to state
    ptrAmps[pairIndices.first] = pairAmplitudes.first;
    ptrAmps[pairIndices.second] = pairAmplitudes.second;
  }
}

/**
 * @brief Applies CNOT Gate to state
 * @return None, State gets manipulated in place
 */
void applyCnotGate(qsim::VectorState& state, int controlBit, int targetBit) {
  assert(controlBit != targetBit);
  std::complex<Real>* ptrAmps = state.data();

#pragma omp parallel for if (state.getQubitSize() >= kMultiThreadThreshold)
  for (std::size_t pairNumber = 0; pairNumber < state.getSize() / 2;
       pairNumber++) {
    std::pair<std::size_t, std::size_t> pairIndices =
        qsim::detail::getPairIndices(pairNumber, targetBit);

    if ((pairIndices.first & (std::size_t{1} << controlBit)) != 0) {
      std::complex<Real> temp = ptrAmps[pairIndices.second];
      ptrAmps[pairIndices.second] = ptrAmps[pairIndices.first];
      ptrAmps[pairIndices.first] = temp;
    }
  }
}

namespace detail {

/**
 *
 * @brief Helper: Calculate new pair of Amplitudes
 * @param 2x2 Matrix and amplitude pair to be calculated
 * @return  pair of new amplitudes
 */
std::pair<std::complex<Real>, std::complex<Real>> calculateAmplitudes(
    const Matrix2& matrix,
    std::pair<std::complex<Real>, std::complex<Real>> pairAmpOld) {
  std::pair<std::complex<Real>, std::complex<Real>> pairAmpNew;

  pairAmpNew.first =
      matrix[0][0] * pairAmpOld.first + matrix[0][1] * pairAmpOld.second;
  pairAmpNew.second =
      matrix[1][0] * pairAmpOld.first + matrix[1][1] * pairAmpOld.second;

  return pairAmpNew;
}

/**
 * @brief Helper Method: Calculates Indices given the pairnumber
 * @param Pairnumber, chosen Qubit
 * @return pair of Indices for certain pair Number
 */
std::pair<std::size_t, std::size_t> getPairIndices(std::size_t pairNumber,
                                                   int qubit) {
  // find pair of amplitudes through bitmasking
  std::size_t right = ((std::size_t{1} << qubit) - 1) &
                      pairNumber;  // Bit masking 100 -> 011, only keeps bits
                                   // of right from the inserted qubit.
  std::size_t left =
      (pairNumber >> qubit)
      << (qubit + 1);  // lose right side bits and fill with zeros

  std::size_t pair0Index = left | right;  // e.g. Pair 01, q = 1 -> 001
  std::size_t pair1Index = pair0Index | (std::size_t{1} << qubit);  // 011

  std::pair<std::size_t, std::size_t> pairIndices = {pair0Index, pair1Index};
  return pairIndices;
}

}  // namespace detail

}  // namespace qsim
