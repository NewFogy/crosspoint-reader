#pragma once

#include <cstdint>

// Idle timer for a Wi-Fi sync session (the File Transfer screen). The radio stays on
// only while the owner is using it: the session ends after idleLimitMs with no
// request, and never while a transfer is running. Times are millis() values; the
// arithmetic is wrap-safe. An idle limit of 0 turns the timeout off.
// A build can change the default with -DCROSSPOINT_SYNC_IDLE_MS=<milliseconds>.
#ifndef CROSSPOINT_SYNC_IDLE_MS
#define CROSSPOINT_SYNC_IDLE_MS (5UL * 60UL * 1000UL)
#endif

class SyncSession {
 public:
  static constexpr uint32_t DEFAULT_IDLE_LIMIT_MS = CROSSPOINT_SYNC_IDLE_MS;

  explicit constexpr SyncSession(uint32_t idleLimitMs = DEFAULT_IDLE_LIMIT_MS) : idleLimitMs_(idleLimitMs) {}

  void start(uint32_t nowMs) {
    started_ = true;
    busy_ = false;
    lastActivityMs_ = nowMs;
  }

  // Record that something happened at activityMs. An older time than the one already
  // known is ignored, so a late report cannot shorten the session.
  void noteActivity(uint32_t activityMs) {
    if (started_ && static_cast<int32_t>(activityMs - lastActivityMs_) > 0) lastActivityMs_ = activityMs;
  }

  // A transfer started or finished. Finishing counts as activity, so the idle time
  // restarts when the transfer ends instead of when it began.
  void setBusy(bool busy, uint32_t nowMs) {
    if (!started_) return;
    if (busy_ && !busy) lastActivityMs_ = nowMs;
    busy_ = busy;
  }

  bool busy() const { return busy_; }

  bool expired(uint32_t nowMs) const {
    if (!started_ || busy_ || idleLimitMs_ == 0) return false;
    return static_cast<uint32_t>(nowMs - lastActivityMs_) >= idleLimitMs_;
  }

  // Milliseconds left before the session ends. The full limit while busy, 0 once expired.
  uint32_t remainingMs(uint32_t nowMs) const {
    if (!started_ || idleLimitMs_ == 0) return idleLimitMs_;
    if (busy_) return idleLimitMs_;
    const uint32_t idle = static_cast<uint32_t>(nowMs - lastActivityMs_);
    return idle >= idleLimitMs_ ? 0 : idleLimitMs_ - idle;
  }

  uint32_t idleLimitMs() const { return idleLimitMs_; }

 private:
  uint32_t idleLimitMs_;
  uint32_t lastActivityMs_ = 0;
  bool started_ = false;
  bool busy_ = false;
};
