#pragma once

#include <complex>
#include <type_traits>
#include <vector>

#include "qsim/precision.hpp"
#include "qsim/state.hpp"

constexpr double kTol = (std::is_same_v<qsim::Real, double>) ? 1e-9 : 1e-6;

void compareStates(qsim::VectorState& got,
                   const std::vector<std::complex<double>>& want, double tol);
void compareStates(qsim::VectorState& got, qsim::VectorState& want, double tol);
