#include <gtest/gtest.h>

#include "UsbWake.h"

using usb_wake::Reason;
using usb_wake::Tracker;

namespace {
constexpr unsigned long LIMIT = usb_wake::RELEASE_WAIT_MS;
}

TEST(UsbWake, NothingPressedIsNoWake) {
  Tracker t;
  EXPECT_EQ(t.update(0, false, false, false), Reason::None);
  EXPECT_EQ(t.update(100, false, false, false), Reason::None);
}

TEST(UsbWake, AClickOnThePowerButtonWakes) {
  Tracker t;
  t.update(0, false, false, false);
  EXPECT_EQ(t.update(100, true, false, false), Reason::PowerButton);
}

TEST(UsbWake, EitherSideKeyWakes) {
  for (bool up : {true, false}) {
    Tracker t;
    t.update(0, false, false, false);
    EXPECT_EQ(t.update(100, false, up, !up), Reason::SideKey);
  }
}

// The 3 s hold that put the device to sleep may still be down when this starts. It must not
// wake the device at once.
TEST(UsbWake, AButtonStillHeldFromTheSleepHoldDoesNotWake) {
  Tracker t;
  EXPECT_EQ(t.update(0, true, false, false), Reason::None);
  EXPECT_EQ(t.update(100, true, false, false), Reason::None);
  EXPECT_EQ(t.update(200, false, false, false), Reason::None);  // released: now armed
  EXPECT_EQ(t.update(300, true, false, false), Reason::PowerButton);
}

TEST(UsbWake, ASideKeyHeldAtStartMustAlsoBeReleasedFirst) {
  Tracker t;
  EXPECT_EQ(t.update(0, false, true, false), Reason::None);
  EXPECT_EQ(t.update(100, false, false, false), Reason::None);
  EXPECT_EQ(t.update(200, false, false, true), Reason::SideKey);
}

TEST(UsbWake, AStuckKeyDoesNotKeepTheDeviceAsleepForEver) {
  // After the release wait, a level counts as a wake request even if it was never seen released.
  Tracker t;
  EXPECT_EQ(t.update(0, false, true, false), Reason::None);
  EXPECT_EQ(t.update(LIMIT - 1, false, true, false), Reason::None);
  EXPECT_EQ(t.update(LIMIT, false, true, false), Reason::SideKey);
}

TEST(UsbWake, ThePowerButtonWinsWhenBothAreDown) {
  Tracker t;
  t.update(0, false, false, false);
  EXPECT_EQ(t.update(100, true, true, true), Reason::PowerButton);
}

TEST(UsbWake, ThePollIsFastEnoughForAHalfSecondWake) {
  // A click is at least one poll long; the device must see it well inside 0.5 s.
  EXPECT_LE(usb_wake::POLL_MS, 100u);
}
