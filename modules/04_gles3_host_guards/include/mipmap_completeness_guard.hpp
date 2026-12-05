#pragma once
#include <cstdint>

namespace portkit::gles_guard {
template <typename Complete, typename Generate, typename Restore>
class mipmap_completeness_guard {
 public:
  mipmap_completeness_guard(Complete complete, Generate generate, Restore restore)
      : restore_(restore), was_complete_(complete()) {
    if (!was_complete_) generate();
  }
  ~mipmap_completeness_guard() { restore_(was_complete_); }
  mipmap_completeness_guard(const mipmap_completeness_guard&) = delete;
 private:
  Restore restore_;
  bool was_complete_;
};
}  // namespace portkit::gles_guard
