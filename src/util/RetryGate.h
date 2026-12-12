#pragma once

// Spaces out the retries of an action that keeps failing, so a bad bus is not hammered
// on every loop pass. Pure logic: the caller supplies the time (32-bit, wrap-safe).

#include <cstdint>

namespace controls {

class RetryGate {
 public:
  explicit constexpr RetryGate(uint32_t delayMs) : delayMs_(delayMs) {}

  bool allowed(uint32_t nowMs) const { return !waiting_ || nowMs - failedAtMs_ >= delayMs_; }

  void failed(uint32_t nowMs) {
    waiting_ = true;
    failedAtMs_ = nowMs;
  }

  void succeeded() { waiting_ = false; }

 private:
  uint32_t delayMs_;
  uint32_t failedAtMs_ = 0;
  bool waiting_ = false;
};

}  // namespace controls
