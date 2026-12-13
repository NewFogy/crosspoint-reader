#pragma once

// When a sleeping PaperDIY that is powered by USB wakes.
//
// With USB connected the PM1 cannot cut power, so the board stays up in a light-sleep loop (see
// HalPowerManager.cpp) and looks at the power button and the two side keys every POLL_MS. A press
// of any of them wakes it. Anything still held from the sleep hold must be let go first, so that
// the hold that put the device to sleep does not wake it again at once. Pure logic, tested on the host.

namespace usb_wake {

// Source: our choice. A click is longer than this, and the first-flash check is a wake within 0.5 s
// (docs/paperdiy.md, checklist item 13).
constexpr unsigned long POLL_MS = 100;
// Source: our choice, carried over from the earlier deep-sleep path (a held key must not keep the
// device asleep for ever). After this long a held level counts as a wake request.
constexpr unsigned long RELEASE_WAIT_MS = 5000;

enum class Reason { None, PowerButton, SideKey };

class Tracker {
 public:
  Reason update(unsigned long nowMs, bool powerDown, bool upDown, bool downDown) {
    if (!started_) {
      started_ = true;
      startMs_ = nowMs;
    }
    const bool anyDown = powerDown || upDown || downDown;
    if (!armed_) {
      armed_ = !anyDown || nowMs - startMs_ >= RELEASE_WAIT_MS;
      if (!armed_) return Reason::None;
    }
    if (powerDown) return Reason::PowerButton;
    if (upDown || downDown) return Reason::SideKey;
    return Reason::None;
  }

 private:
  bool started_ = false;
  bool armed_ = false;
  unsigned long startMs_ = 0;
};

}  // namespace usb_wake
