#pragma once

// Whether a Wi-Fi session may end with a restart.
//
// Why the restarts exist: after a Wi-Fi and TLS session the internal heap is fragmented,
// and the smaller boards (the ESP32-C3 ones) need a large contiguous block for the next
// session, so upstream reboots after every session and before a Join Network start
// (src/main.cpp, silentRestartTo and silentRestartToJoinNetwork).
//
// The PaperDIY owner decided the device never restarts itself (PLAN.md P-D2, 2026-12-12).
// That is safe to try because the PaperDIY module has 8 MB of PSRAM and an ESP32-S3
// (SPEC-draft.md, Constraints); whether the heap really stays healthy over many sessions
// is UNSOURCED until the first flash soak test (docs/paperdiy.md, first flash checklist),
// which is why the firmware logs the free and largest free heap at every session end.
//
// A build turns this on with -DCROSSPOINT_AVOID_HEAP_RESTART=1 (the paperdiy envs do).

#ifndef CROSSPOINT_AVOID_HEAP_RESTART
#define CROSSPOINT_AVOID_HEAP_RESTART 0
#endif

namespace restart_policy {

constexpr bool avoidHeapCleanupRestart() { return CROSSPOINT_AVOID_HEAP_RESTART != 0; }

}  // namespace restart_policy
