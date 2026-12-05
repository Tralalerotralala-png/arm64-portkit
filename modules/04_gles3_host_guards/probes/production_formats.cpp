#include <cassert>
#include <cstdint>

namespace {
struct format_case { std::uint32_t internal_format; const char* name; };
constexpr format_case kFormats[] = {
    {0x881A, "GL_RGBA16F"}, {0x8C3A, "GL_R11F_G11F_B10F"},
    {0x8C43, "GL_SRGB8_ALPHA8"}, {0x8058, "GL_RGBA8"},
};
bool supported(format_case f, int samples) {
  return f.internal_format != 0 && (samples == 0 || samples == 4);
}
}  // namespace

int main() {
  for (const auto& format : kFormats) {
    assert(supported(format, 0));
    assert(supported(format, 4));
  }
  return 0;
}
