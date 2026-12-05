#include "../modules/02_arm64_recomp_rt/include/abi_mask.hpp"
#include "../modules/02_arm64_recomp_rt/include/exclusive_monitor.hpp"
#include "../modules/04_gles3_host_guards/include/color_copy_guard.hpp"
#include "../modules/04_gles3_host_guards/include/context_isolation.hpp"
#include "../modules/04_gles3_host_guards/include/gl_trace.hpp"
#include "../modules/04_gles3_host_guards/include/mipmap_completeness_guard.hpp"
#include "../modules/04_gles3_host_guards/include/color_source_blit.h"
#include "../modules/04_gles3_host_guards/include/mipmap_guard.h"
#include "../modules/04_gles3_host_guards/include/stencil_scope.h"
#include "../modules/04_gles3_host_guards/include/uniform_tracker.h"
#include "../modules/04_gles3_host_guards/include/gl_trace.h"
#include "../modules/04_gles3_host_guards/include/vao_isolation.h"
#include "../modules/04_gles3_host_guards/include/stencil_scope.hpp"
#include "../modules/04_gles3_host_guards/include/uniform_tracker.hpp"
#include <cassert>
#include <atomic>

int main() {
  std::atomic<std::uint64_t> value{4};
  portkit::arm64::exclusive_monitor monitor;
  auto old = monitor.load_exclusive(value);
  assert(monitor.store_exclusive(value, old + 1) == 0);
  std::uint64_t raw = 7;
  assert(monitor.loadExclusive(raw) == 7);
  assert(monitor.storeExclusive(raw, 8) == 0 && raw == 8);
  assert(portkit::arm64::narrow_register<std::uint8_t>(0x100u) == 0u);
  portkit::gles_guard::uniform_tracker tracker;
  tracker.remember(1, 2, 3);
  assert(tracker.size(1, 2) == 3);
  assert(portkit::gles_guard::ToGlBool(true) == 1);
  return 0;
}

