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
  // A transfer keeps the session alive, but never for longer than this from when it started, so a
  // client that trickles data cannot hold the radio on for ever. Source: our choice (30 minutes is
  // far longer than an e-book takes over Wi-Fi); the idle limit of 0 still means no limit at all.
  static constexpr uint32_t BUSY_LIMIT_MS = 30UL * 60UL * 1000UL;
  // No activity and no transfer can keep a session longer than this: a page left open that keeps asking for the
  // device status would otherwise keep the radio on for ever. Source: our choice (an hour is far more than a
  // sync needs on a 140 mAh battery); the idle limit of 0 still means no limit at all.
  static constexpr uint32_t SESSION_LIMIT_MS = 60UL * 60UL * 1000UL;

  explicit constexpr SyncSession(uint32_t idleLimitMs = DEFAULT_IDLE_LIMIT_MS) : idleLimitMs_(idleLimitMs) {}

  void start(uint32_t nowMs) {
    started_ = true;
    busy_ = false;
    startedMs_ = nowMs;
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
    if (!busy_ && busy) busySinceMs_ = nowMs;
    busy_ = busy;
  }

  bool busy() const { return busy_; }

  bool expired(uint32_t nowMs) const {
    if (!started_ || idleLimitMs_ == 0) return false;
    if (static_cast<uint32_t>(nowMs - startedMs_) >= SESSION_LIMIT_MS) return true;
    if (busy_) return static_cast<uint32_t>(nowMs - busySinceMs_) >= BUSY_LIMIT_MS;
    return static_cast<uint32_t>(nowMs - lastActivityMs_) >= idleLimitMs_;
  }

  // Milliseconds left before the session ends. The full limit while busy (or what is left of the busy
  // cap, if that is less), 0 once expired.
  uint32_t remainingMs(uint32_t nowMs) const {
    if (!started_ || idleLimitMs_ == 0) return idleLimitMs_;
    const uint32_t sinceStart = static_cast<uint32_t>(nowMs - startedMs_);
    const uint32_t ceilingLeft = sinceStart >= SESSION_LIMIT_MS ? 0 : SESSION_LIMIT_MS - sinceStart;
    uint32_t left = 0;
    if (busy_) {
      const uint32_t busyFor = static_cast<uint32_t>(nowMs - busySinceMs_);
      const uint32_t capLeft = busyFor >= BUSY_LIMIT_MS ? 0 : BUSY_LIMIT_MS - busyFor;
      left = capLeft < idleLimitMs_ ? capLeft : idleLimitMs_;
    } else {
      const uint32_t idle = static_cast<uint32_t>(nowMs - lastActivityMs_);
      left = idle >= idleLimitMs_ ? 0 : idleLimitMs_ - idle;
    }
    return left < ceilingLeft ? left : ceilingLeft;
  }

  uint32_t idleLimitMs() const { return idleLimitMs_; }

 private:
  uint32_t idleLimitMs_;
  uint32_t startedMs_ = 0;
  uint32_t lastActivityMs_ = 0;
  uint32_t busySinceMs_ = 0;
  bool started_ = false;
  bool busy_ = false;
};
