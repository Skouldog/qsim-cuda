#pragma once
#include <complex>
#include <cstddef>

#include "qsim/precision.hpp"

namespace qsim {
namespace gpu {

class DeviceBuffer {
 public:
  explicit DeviceBuffer(std::size_t numAmps);

  ~DeviceBuffer();

  DeviceBuffer(const DeviceBuffer&) = delete;

  DeviceBuffer& operator=(const DeviceBuffer&) = delete;

  DeviceBuffer(DeviceBuffer&& other) noexcept;

  DeviceBuffer& operator=(DeviceBuffer&& other) noexcept;

  std::complex<Real>* data() { return d_amps_; }
  std::size_t getSize() const { return size_; }
  std::size_t getSizeBytes() const {
    return size_ * sizeof(std::complex<Real>);
  }

 private:
  std::complex<Real>* d_amps_;
  std::size_t size_;
};

}  // namespace gpu
}  // namespace qsim
