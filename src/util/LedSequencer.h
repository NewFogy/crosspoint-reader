#pragma once

// Decides what a single on/off LED should do at a given time.
//
// Pure logic: the caller supplies the time and writes the returned level to the
// pin. One-shot patterns play over a steady "held" level and then fall back to it.
// Elapsed time uses unsigned 32-bit subtraction, so it survives the millis() wrap.
// A finished pattern is forgotten at once, so it can never restart when the elapsed
// time grows very large.

#include <array>
#include <cstddef>
#include <cstdint>

namespace controls {

enum class LedPattern : uint8_t {
  None,
  Flash,        // one short pulse: a key was accepted
  DoubleFlash,  // two pulses: a key was refused
  Tick,         // a very short pulse: a hold mark was crossed
  Notch,        // a short dark gap: a hold mark was crossed while the LED is held on
};

class LedSequencer {
 public:
  void play(LedPattern pattern, uint32_t nowMs) {
    pattern_ = pattern;
    startMs_ = nowMs;
  }

  void cancel() { pattern_ = LedPattern::None; }

  void setHeld(bool held) { held_ = held; }

  bool level(uint32_t nowMs) {
    bool shot = false;
    if (playing(nowMs, &shot)) return shot;
    return held_;
  }

  bool busy(uint32_t nowMs) {
    bool ignored = false;
    return playing(nowMs, &ignored);
  }

 private:
  struct Segment {
    bool on;
    uint32_t durationMs;
  };

  // The patterns come from the owner's spec R6 (one flash, a double flash, a tick, a dark notch); the lengths
  // below are UNSOURCED: tune on the device, first flash checklist item 6.
  static constexpr std::array<Segment, 1> FLASH = {{{true, 80}}};
  static constexpr std::array<Segment, 3> DOUBLE_FLASH = {{{true, 80}, {false, 120}, {true, 80}}};
  static constexpr std::array<Segment, 1> TICK = {{{true, 60}}};
  static constexpr std::array<Segment, 1> NOTCH = {{{false, 150}}};

  // The segments of a pattern, found by looking it up (None has none).
  struct Shot {
    const Segment* segments;
    size_t count;
  };
  static constexpr Shot shotFor(LedPattern pattern) {
    switch (pattern) {
      case LedPattern::Flash:
        return {FLASH.data(), FLASH.size()};
      case LedPattern::DoubleFlash:
        return {DOUBLE_FLASH.data(), DOUBLE_FLASH.size()};
      case LedPattern::Tick:
        return {TICK.data(), TICK.size()};
      case LedPattern::Notch:
        return {NOTCH.data(), NOTCH.size()};
      case LedPattern::None:
        break;
    }
    return {nullptr, 0};
  }

  // True while a one-shot is running; `level` then holds what it asks for. A finished pattern is forgotten.
  bool playing(uint32_t nowMs, bool* level) {
    uint32_t elapsed = nowMs - startMs_;
    const Shot shot = shotFor(pattern_);
    for (size_t i = 0; i < shot.count; ++i) {
      if (elapsed < shot.segments[i].durationMs) {
        *level = shot.segments[i].on;
        return true;
      }
      elapsed -= shot.segments[i].durationMs;
    }
    pattern_ = LedPattern::None;
    return false;
  }

  LedPattern pattern_ = LedPattern::None;
  uint32_t startMs_ = 0;
  bool held_ = false;
};

}  // namespace controls
