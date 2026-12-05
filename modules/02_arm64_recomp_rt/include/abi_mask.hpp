#pragma once
#include <cstdint>

namespace portkit::arm64 {
template <typename T> constexpr T narrow_register(std::uint64_t value) noexcept {
  static_assert(sizeof(T) <= sizeof(std::uint64_t), "narrow type required");
  if constexpr (sizeof(T) == sizeof(std::uint64_t)) return static_cast<T>(value);
  return static_cast<T>(value & ((std::uint64_t{1} << (sizeof(T) * 8)) - 1));
}
template <> constexpr bool narrow_register<bool>(std::uint64_t value) noexcept { return (value & 1u) != 0; }
}  // namespace portkit::arm64

