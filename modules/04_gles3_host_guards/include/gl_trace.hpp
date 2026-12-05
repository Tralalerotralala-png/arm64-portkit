#pragma once
#include <cstdint>

namespace portkit::gles_guard {
template <typename ErrorFn, typename LogFn>
void trace_error(const char* site, ErrorFn error, LogFn log) {
  const std::uint32_t value = error();
  if (value != 0) log(site, value);
}
}  // namespace portkit::gles_guard

