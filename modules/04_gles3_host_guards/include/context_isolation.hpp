#pragma once
#include <utility>

namespace portkit::gles_guard {
template <typename State, typename Capture, typename Restore, typename Callback>
auto isolated(State initial, Capture capture, Restore restore, Callback callback) {
  State saved = capture(initial);
  auto result = callback();
  restore(saved);
  return result;
}
}  // namespace portkit::gles_guard

