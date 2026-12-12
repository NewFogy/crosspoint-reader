#pragma once

// How the two PaperDIY orientation settings become a panel rotation and a key swap.
//
// "Power button on top" turns the panel upside down (rotation 2) relative to the factory
// layout. The board profile's keys are right for the build default, so turning the screen
// away from that default trades the two side keys, and the owner's "reverse side keys"
// trades them once more. Pure logic, so it is tested on the host.

#include <cstdint>

namespace controls {

struct PanelOrientation {
  uint8_t rotation;  // panel quarter turns: 0 = factory layout, 2 = upside down
  bool swapKeys;     // trade which side key is "up" and which is "down"
};

constexpr PanelOrientation orientationFor(bool powerButtonTop, bool reverseKeys, bool buildDefaultPowerButtonTop) {
  return {static_cast<uint8_t>(powerButtonTop ? 2 : 0), (powerButtonTop != buildDefaultPowerButtonTop) != reverseKeys};
}

}  // namespace controls
