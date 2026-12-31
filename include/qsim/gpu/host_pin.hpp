#pragma once

#include <complex>
#include <cstddef>

#include "qsim/precision.hpp"

namespace qsim {
namespace gpu {
class HostPin {
 public:
  explicit HostPin(std::complex<Real>* hostAmps, std::size_t numAmps);

  ~HostPin();

  HostPin(const HostPin&) = delete;

  HostPin& operator=(const HostPin&) = delete;

  HostPin(HostPin&& other) = delete;

  HostPin& operator=(HostPin&& other) = delete;

 private:
  std::complex<Real>* hostAmps_;
};
}  // namespace gpu
}  // namespace qsim
