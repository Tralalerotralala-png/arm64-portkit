#pragma once
#include <cstdint>

namespace portkit::gles_guard {
constexpr std::uint8_t ToGlBool(bool value) noexcept { return value ? 1u : 0u; }

template <typename Capture, typename Bind, typename Restore, typename Callback>
auto vao_isolation(Capture capture, Bind bind_zero, Restore restore, Callback callback) {
  auto state = capture();
  bind_zero();
  try {
    auto result = callback();
    restore(state);
    return result;
  } catch (...) {
    restore(state);
    throw;
  }
}
}  // namespace portkit::gles_guard
