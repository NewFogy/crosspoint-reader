#pragma once

// The PaperDIY control timings, written down once. Small on purpose: the settings
// header includes it for the idle default.

#include <cstdint>

namespace controls {

// A build can shorten the lock sleep for end-to-end tests: -DCROSSPOINT_LOCK_SLEEP_MS=<ms>.
#ifndef CROSSPOINT_LOCK_SLEEP_MS
#define CROSSPOINT_LOCK_SLEEP_MS (3UL * 60UL * 1000UL)
#endif
// A locked device sleeps after this long.
constexpr unsigned long LOCK_SLEEP_MS = CROSSPOINT_LOCK_SLEEP_MS;
// A running transfer or update delays the lock sleep, but never by more than this.
// Screens such as the Wi-Fi choice always ask to stay awake, and a locked device
// cannot use them.
constexpr unsigned long LOCK_BLOCK_CAP_MS = 15UL * 60UL * 1000UL;
// The idle sleep default (a setting) on the PaperDIY.
constexpr uint8_t IDLE_SLEEP_MINUTES = 15;

}  // namespace controls
