#pragma once

// The PaperDIY power button, lock and status LED rules.
//
// Pure logic: each step takes one frame of raw input and the time, and says what the
// device should do. No hardware, no clock of its own, so the rules run the same on
// the device, in the simulator and in host tests.
//
//   power click          lock on or off
//   power hold (~3 s)    sleep now (reported by the input layer as `powerHoldReached`)
//   locked for 3 min     sleep, unless a transfer is running (the clock waits, up to a cap)
//   side key accepted    one LED flash        (can be switched off)
//   side key held        a short tick at the Back and Home marks (same switch)
//   side key while locked  two flashes, always
//   power held down      LED on, with a dark notch at the sleep mark
//
// The 15 minute idle sleep belongs to the firmware's own idle timer; this header only
// holds the number so it is written down once and tested.

#include <cstdint>

#include "ControlTimings.h"
#include "LedSequencer.h"

namespace controls {

struct ControlsInput {
  bool powerClicked = false;      // a short power press ended on this frame
  bool powerDown = false;         // the power button is held down right now
  bool powerHoldReached = false;  // held to the sleep mark on this frame
  bool keyPressStarted = false;   // a side key went down on this frame
  bool keyHoldReached = false;    // a side key crossed the Back/Confirm mark
  bool keyLongReached = false;    // a side key crossed the Home mark
};

struct ControlsOutput {
  bool maskInput = false;  // hide the keys from the rest of the firmware
  bool sleep = false;      // go to sleep now
  bool ledOn = false;      // the level to put on the status LED
};

class PaperDiyControls {
 public:
  void setKeyFlashEnabled(bool enabled) { keyFlash_ = enabled; }

  ControlsOutput step(const ControlsInput& in, unsigned long nowMs, bool sleepBlocked) {
    if (in.powerClicked) toggleLock(nowMs);
    ControlsOutput out;
    out.sleep = in.powerHoldReached || lockSleepDue(nowMs, sleepBlocked);
    playKeyPatterns(in, nowMs);
    if (in.powerHoldReached) led_.play(LedPattern::Notch, nowMs);
    led_.setHeld(in.powerDown);
    out.maskInput = locked_;
    out.ledOn = led_.level(nowMs);
    return out;
  }

 private:
  void toggleLock(unsigned long nowMs) {
    locked_ = !locked_;
    lastUnblockedMs_ = nowMs;
    lockedSinceMs_ = nowMs;
  }

  // While a transfer runs the lock clock waits, so the 3 minutes count from its end.
  // The wait has a cap, so a screen that always asks to stay awake cannot hold a
  // locked device up for ever.
  bool lockSleepDue(unsigned long nowMs, bool blocked) {
    if (!locked_) return false;
    // The cap counts from the lock whether or not the block has ended, so a block that ends at minute 14 cannot
    // push the sleep to minute 17.
    if (nowMs - lockedSinceMs_ >= LOCK_BLOCK_CAP_MS) return true;
    if (blocked) {
      lastUnblockedMs_ = nowMs;
      return false;
    }
    return nowMs - lastUnblockedMs_ >= LOCK_SLEEP_MS;
  }

  void playKeyPatterns(const ControlsInput& in, unsigned long nowMs) {
    if (in.keyPressStarted && locked_) {
      led_.play(LedPattern::DoubleFlash, nowMs);  // a warning: always shown
      return;
    }
    if (locked_ || !keyFlash_) return;
    if (in.keyPressStarted) led_.play(LedPattern::Flash, nowMs);
    if (in.keyHoldReached || in.keyLongReached) led_.play(LedPattern::Tick, nowMs);
  }

  LedSequencer led_;
  bool locked_ = false;
  bool keyFlash_ = true;
  unsigned long lastUnblockedMs_ = 0;  // the last frame the lock sleep clock was not held back
  unsigned long lockedSinceMs_ = 0;    // when the lock was last turned on
};

}  // namespace controls
