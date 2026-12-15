#include "test_util.hpp"

#include <complex>
#include <cstddef>
#include <vector>

#include "gtest/gtest.h"
#include "qsim/precision.hpp"
#include "qsim/state.hpp"

void compareStates(qsim::VectorState& got,
                   const std::vector<std::complex<double>>& want, double tol) {
  std::complex<qsim::Real>* ptrStateVector = got.data();
  ASSERT_EQ(got.getSize(), want.size());

  for (std::size_t i = 0; i < got.getSize(); i++) {
    EXPECT_NEAR(std::abs(static_cast<std::complex<double>>(ptrStateVector[i]) -
                         want.at(i)),
                0.0, tol);
  }
}

void compareStates(qsim::VectorState& got, qsim::VectorState& want,
                   double tol) {
  std::complex<qsim::Real>* ptrStateVector = got.data();
  std::complex<qsim::Real>* ptrWantStateVector = want.data();

  ASSERT_EQ(got.getSize(), want.getSize());

  for (std::size_t i = 0; i < got.getSize(); i++) {
    EXPECT_NEAR(std::abs(ptrStateVector[i] - ptrWantStateVector[i]), 0.0, tol);
  }
}
