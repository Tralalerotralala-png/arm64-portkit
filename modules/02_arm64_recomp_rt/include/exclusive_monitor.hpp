#pragma once
#include <atomic>
#include <cstdint>

namespace portkit::arm64 {
class exclusive_monitor {
 public:
  std::uint64_t load_exclusive(const std::atomic<std::uint64_t>& value) {
    address_ = &value;
    observed_ = value.load(std::memory_order_acquire);
    return observed_;
  }
  std::uint32_t store_exclusive(std::atomic<std::uint64_t>& value, std::uint64_t next) {
    if (address_ != &value) return 1;
    auto expected = observed_;
    const bool exchanged = value.compare_exchange_strong(expected, next,
        std::memory_order_acq_rel, std::memory_order_acquire);
    address_ = nullptr;
    return exchanged ? 0u : 1u;
  }
  void clear_exclusive() noexcept { address_ = nullptr; }
 private:
  const void* address_ = nullptr;
  std::uint64_t observed_ = 0;
};
}  // namespace portkit::arm64

