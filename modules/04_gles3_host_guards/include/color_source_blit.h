#pragma once
#include <cstdint>
#include <unordered_map>

namespace portkit::gles_guard {
struct blit_key { std::uintptr_t context; std::uint32_t format, width, height; bool operator==(const blit_key& o) const { return context == o.context && format == o.format && width == o.width && height == o.height; } };
struct blit_key_hash { std::size_t operator()(const blit_key& k) const noexcept { return k.context ^ (static_cast<std::size_t>(k.format) << 7) ^ (static_cast<std::size_t>(k.width) << 17) ^ (static_cast<std::size_t>(k.height) << 29); } };

template <typename Resolve, typename Blit, typename Save, typename Restore>
void color_source_blit(std::uintptr_t egl_context, std::uint32_t source, std::uint32_t destination,
                       std::uint32_t format, std::uint32_t width, std::uint32_t height,
                       bool multisampled, Resolve resolve, Blit blit, Save save, Restore restore) {
  static std::unordered_map<blit_key, std::uint32_t, blit_key_hash> cache;
  const blit_key key{egl_context, format, width, height};
  save();
  if (multisampled) {
    auto& resolved = cache[key];
    if (resolved == 0) resolved = destination + 1;  // host allocates the scratch target.
    resolve(source, resolved, width, height, format);
    blit(resolved, destination, width, height, format, true);
  } else {
    blit(source, destination, width, height, format, false);
  }
  restore();
}
}  // namespace portkit::gles_guard
