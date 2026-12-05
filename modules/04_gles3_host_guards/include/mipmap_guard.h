#pragma once
#include <cstdint>

namespace portkit::gles_guard {
template <typename Get, typename Set, typename Restore>
class mipmap_guard {
 public:
  mipmap_guard(Get get, Set set, Restore restore, std::int32_t requested)
      : restore_(restore), previous_(get()) {
    set(previous_ < 0 ? 0 : (previous_ < requested ? previous_ : requested));
  }
  ~mipmap_guard() { restore_(previous_); }
  mipmap_guard(const mipmap_guard&) = delete;
 private:
  Restore restore_;
  std::int32_t previous_;
};
}  // namespace portkit::gles_guard
