// How the two PaperDIY orientation settings become a panel rotation and a key swap.
// Pure logic.
#include <gtest/gtest.h>

#include "util/PaperDiyOrientation.h"

using controls::orientationFor;
using controls::PanelOrientation;

namespace {
// The build default decides what the board profile's keys mean.
constexpr bool DEFAULT_POWER_TOP = true;
constexpr bool DEFAULT_POWER_BOTTOM = false;
}  // namespace

TEST(PaperDiyOrientation, PowerButtonOnTopTurnsThePanelHalfWay) {
  EXPECT_EQ(orientationFor(true, false, DEFAULT_POWER_TOP).rotation, 2);
  EXPECT_EQ(orientationFor(false, false, DEFAULT_POWER_TOP).rotation, 0);
}

TEST(PaperDiyOrientation, TheBuildDefaultNeedsNoKeySwap) {
  EXPECT_FALSE(orientationFor(true, false, DEFAULT_POWER_TOP).swapKeys);
  EXPECT_FALSE(orientationFor(false, false, DEFAULT_POWER_BOTTOM).swapKeys);
}

TEST(PaperDiyOrientation, TurningTheScreenAwayFromTheDefaultTradesTheKeysToo) {
  EXPECT_TRUE(orientationFor(false, false, DEFAULT_POWER_TOP).swapKeys);
  EXPECT_TRUE(orientationFor(true, false, DEFAULT_POWER_BOTTOM).swapKeys);
}

TEST(PaperDiyOrientation, ReverseKeysTradesThemOnceMore) {
  EXPECT_TRUE(orientationFor(true, true, DEFAULT_POWER_TOP).swapKeys);
  EXPECT_FALSE(orientationFor(false, true, DEFAULT_POWER_TOP).swapKeys);
  EXPECT_TRUE(orientationFor(false, true, DEFAULT_POWER_BOTTOM).swapKeys);
  EXPECT_FALSE(orientationFor(true, true, DEFAULT_POWER_BOTTOM).swapKeys);
}

TEST(PaperDiyOrientation, ReverseKeysNeverTurnsThePanel) {
  EXPECT_EQ(orientationFor(true, true, DEFAULT_POWER_TOP).rotation, 2);
  EXPECT_EQ(orientationFor(false, true, DEFAULT_POWER_TOP).rotation, 0);
}

TEST(PaperDiyOrientation, TheTopKeyIsAlwaysTheOneNearerThePowerButton) {
  // With no owner reversal, the key the firmware calls "up" must be the physical top key
  // in both orientations: the rule keeps screen and keys turning together. Model the two
  // physical keys as positions on the factory layout: key A above key B. In the factory
  // layout (power bottom) A is on top; turned (power top) B is on top. The profile of the
  // default says which GPIO is "up"; a swap moves "up" to the other one.
  for (bool defaultTop : {false, true}) {
    for (bool powerTop : {false, true}) {
      const bool swap = orientationFor(powerTop, false, defaultTop).swapKeys;
      const char profileUp = defaultTop ? 'B' : 'A';  // the GPIO the profile calls up
      const char up = swap ? (profileUp == 'A' ? 'B' : 'A') : profileUp;
      const char physicalTop = powerTop ? 'B' : 'A';
      EXPECT_EQ(up, physicalTop) << "defaultTop=" << defaultTop << " powerTop=" << powerTop;
    }
  }
}

TEST(PaperDiyOrientation, IsUsableAtCompileTime) {
  static_assert(orientationFor(true, false, true).rotation == 2);
  static_assert(!orientationFor(true, false, true).swapKeys);
  SUCCEED();
}
