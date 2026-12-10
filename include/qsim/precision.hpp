#pragma once

#include <type_traits>

namespace qsim {
// number type of the stored amplitudes, float or double
using Real = QSIM_PRECISION;
static_assert(std::is_same_v<QSIM_PRECISION, double> ||
                  std::is_same_v<QSIM_PRECISION, float>,
              "QSIM_PRECISION must be float or double");

}  // namespace qsim
