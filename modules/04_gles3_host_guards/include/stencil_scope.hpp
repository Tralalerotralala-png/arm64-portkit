#pragma once
#include <utility>

namespace portkit::gles_guard {
template <typename State, typename Capture, typename Restore>
class stencil_scope {
 public:
  stencil_scope(Capture capture, Restore restore) : restore_(std::move(restore)), state_(capture()) {}
  ~stencil_scope() { restore_(state_); }
  stencil_scope(const stencil_scope&) = delete;
 private:
  Restore restore_;
  State state_;
};
}  // namespace portkit::gles_guard

