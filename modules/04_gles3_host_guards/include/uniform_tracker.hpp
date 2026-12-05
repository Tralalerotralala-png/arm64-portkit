#pragma once
#include <cstdint>
#include <unordered_map>

namespace portkit::gles_guard {
class uniform_tracker {
 public:
  void remember(std::uint32_t program, std::uint32_t location, std::int32_t array_size) {
    sizes_[key(program, location)] = array_size;
  }
  std::int32_t size(std::uint32_t program, std::uint32_t location) const {
    auto it = sizes_.find(key(program, location));
    return it == sizes_.end() ? 0 : it->second;
  }
 private:
  static std::uint64_t key(std::uint32_t p, std::uint32_t l) { return (std::uint64_t{p} << 32) | l; }
  std::unordered_map<std::uint64_t, std::int32_t> sizes_;
};
}  // namespace portkit::gles_guard

