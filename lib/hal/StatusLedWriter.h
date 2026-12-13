#pragma once

// Writes the status LED level only when it changes, and spaces out the retries of a write that fails (a bad
// bus is not hammered on every loop pass). Pure logic: the caller supplies the time and the function that does
// the write, so it is tested on the host. The first call always writes, so a LED left on by an earlier run goes
// out at boot.

#include <cstdint>
#include <utility>

#include "RetryGate.h"

namespace controls {

class StatusLedWriter {
 public:
  // Source: our choice. The LED flashes last 60 to 150 ms (LedSequencer.h), so a failed write is tried again
  // soon enough to still show a flash, without a write on every loop pass.
  static constexpr uint32_t RETRY_MS = 100;

  // `write(bool)` returns true when the level was applied. True here means the level is applied (or already was).
  template <typename Write>
  bool set(bool on, uint32_t nowMs, Write&& write) {
    if (known_ && on == last_) return true;
    if (!retry_.allowed(nowMs)) return false;
    if (!std::forward<Write>(write)(on)) {
      retry_.failed(nowMs);
      return false;
    }
    retry_.succeeded();
    known_ = true;
    last_ = on;
    return true;
  }

 private:
  bool known_ = false;
  bool last_ = false;
  RetryGate retry_{RETRY_MS};
};

}  // namespace controls
