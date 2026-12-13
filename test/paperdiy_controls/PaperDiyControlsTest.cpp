// The PaperDIY power button, lock and status LED rules. Pure logic: each test feeds
// one "frame" of raw input at a chosen time and checks what the controls ask for.
#include <gtest/gtest.h>

#include "util/PaperDiyControls.h"

using controls::ControlsInput;
using controls::ControlsOutput;
using controls::PaperDiyControls;

namespace {
constexpr unsigned long SEC = 1000;
constexpr unsigned long MIN = 60 * SEC;

ControlsInput none() { return ControlsInput{}; }
ControlsInput powerClick() {
  ControlsInput in;
  in.powerClicked = true;
  return in;
}
ControlsInput keyDown() {
  ControlsInput in;
  in.keyPressStarted = true;
  return in;
}
ControlsInput powerDown() {
  ControlsInput in;
  in.powerDown = true;
  return in;
}

// Locks the controls at `at` and returns them.
ControlsOutput lock(PaperDiyControls& c, unsigned long at) {
  const ControlsOutput out = c.step(powerClick(), at, false);
  EXPECT_TRUE(out.maskInput);
  return out;
}
}  // namespace

// --- the timings are the spec's ------------------------------------------------------

TEST(PaperDiyControlsSpec, LockedSleepsAfterThreeMinutes) { EXPECT_EQ(controls::LOCK_SLEEP_MS, 3 * MIN); }
TEST(PaperDiyControlsSpec, ABlockCanDelayTheLockSleepForFifteenMinutesAtMost) {
  EXPECT_EQ(controls::LOCK_BLOCK_CAP_MS, 15 * MIN);
}
TEST(PaperDiyControlsSpec, IdleSleepsAfterFifteenMinutes) { EXPECT_EQ(controls::IDLE_SLEEP_MINUTES, 15); }

// --- the lock --------------------------------------------------------------------------

TEST(PaperDiyControlsLock, StartsUnlocked) {
  PaperDiyControls c;
  const ControlsOutput out = c.step(none(), 0, false);
  EXPECT_FALSE(out.maskInput);
  EXPECT_FALSE(out.sleep);
  EXPECT_FALSE(out.ledOn);
}

TEST(PaperDiyControlsLock, AClickLocksAndAnotherUnlocks) {
  PaperDiyControls c;
  EXPECT_TRUE(c.step(powerClick(), 1000, false).maskInput);
  EXPECT_TRUE(c.step(none(), 1100, false).maskInput);  // stays locked
  EXPECT_FALSE(c.step(powerClick(), 2000, false).maskInput);
  EXPECT_FALSE(c.step(none(), 2100, false).maskInput);
}

TEST(PaperDiyControlsLock, LockedSleepsAfterThreeMinutesExactly) {
  PaperDiyControls c;
  lock(c, 10 * SEC);
  EXPECT_FALSE(c.step(none(), 10 * SEC + 3 * MIN - 1, false).sleep);
  EXPECT_TRUE(c.step(none(), 10 * SEC + 3 * MIN, false).sleep);
}

TEST(PaperDiyControlsLock, UnlockedNeverSleepsOnTheLockTimer) {
  PaperDiyControls c;
  EXPECT_FALSE(c.step(none(), 10 * MIN, false).sleep);  // the idle timer is the firmware's, not ours
}

TEST(PaperDiyControlsLock, UnlockingStopsTheTimerAndLockingAgainRestartsIt) {
  PaperDiyControls c;
  lock(c, 0);
  c.step(powerClick(), 2 * MIN, false);  // unlock
  EXPECT_FALSE(c.step(none(), 10 * MIN, false).sleep);
  lock(c, 11 * MIN);
  EXPECT_FALSE(c.step(none(), 11 * MIN + 2 * MIN, false).sleep);
  EXPECT_TRUE(c.step(none(), 11 * MIN + 3 * MIN, false).sleep);
}

TEST(PaperDiyControlsLock, ARunningTransferDelaysTheLockSleep) {
  PaperDiyControls c;
  lock(c, 0);
  EXPECT_FALSE(c.step(none(), 3 * MIN, true).sleep);        // blocked: no sleep
  EXPECT_FALSE(c.step(none(), 10 * MIN, true).sleep);       // still blocked
  EXPECT_FALSE(c.step(none(), 10 * MIN + 1, false).sleep);  // the clock restarts when the block ends
  EXPECT_FALSE(c.step(none(), 10 * MIN + 3 * MIN - 1, false).sleep);
  EXPECT_TRUE(c.step(none(), 10 * MIN + 3 * MIN + 1, false).sleep);
}

// Some screens (Wi-Fi choice, text entry) always ask to stay awake. A locked device
// cannot use them, so they must not keep it awake for ever on a small battery.
TEST(PaperDiyControlsLock, ABlockThatNeverEndsStillSleepsAtTheCap) {
  PaperDiyControls c;
  lock(c, 5 * SEC);
  for (unsigned long t = 5 * SEC; t < 5 * SEC + controls::LOCK_BLOCK_CAP_MS; t += 30 * SEC) {
    EXPECT_FALSE(c.step(none(), t, true).sleep) << "at " << t;
  }
  EXPECT_FALSE(c.step(none(), 5 * SEC + controls::LOCK_BLOCK_CAP_MS - 1, true).sleep);
  EXPECT_TRUE(c.step(none(), 5 * SEC + controls::LOCK_BLOCK_CAP_MS, true).sleep);
}

TEST(PaperDiyControlsLock, TheCapCountsFromTheLockNotFromTheLastBlock) {
  PaperDiyControls c;
  lock(c, 0);
  EXPECT_FALSE(c.step(none(), 1 * MIN, true).sleep);
  EXPECT_FALSE(c.step(none(), 14 * MIN, true).sleep);  // each block restarts the 3 minutes...
  EXPECT_TRUE(c.step(none(), 15 * MIN, true).sleep);   // ...but not the cap
}

// "15 minutes at most from the lock" (SPEC-draft.md, R6): the cap holds even when the block ends before it. A block
// that ends at minute 14 must not buy three more minutes past the cap.
TEST(PaperDiyControlsLock, ABlockThatEndsLateStillSleepsAtTheCap) {
  PaperDiyControls c;
  lock(c, 0);
  EXPECT_FALSE(c.step(none(), 14 * MIN, true).sleep);              // blocked until minute 14
  EXPECT_FALSE(c.step(none(), 14 * MIN + 30 * SEC, false).sleep);  // unblocked: the 3 minutes start now
  EXPECT_TRUE(c.step(none(), 15 * MIN, false).sleep) << "the cap is 15 minutes from the lock, blocked or not";
}

TEST(PaperDiyControlsLock, WithNoBlockTheCapChangesNothing) {
  PaperDiyControls c;
  lock(c, 0);
  EXPECT_FALSE(c.step(none(), 3 * MIN - 1, false).sleep);
  EXPECT_TRUE(c.step(none(), 3 * MIN, false).sleep);
}

TEST(PaperDiyControlsLock, WorksAcrossTheMillisWrap) {
  constexpr unsigned long NEAR_WRAP = static_cast<unsigned long>(-1) - 60 * SEC;
  PaperDiyControls c;
  lock(c, NEAR_WRAP);
  EXPECT_FALSE(c.step(none(), NEAR_WRAP + 3 * MIN - 1, false).sleep);  // this sum wraps past zero
  EXPECT_TRUE(c.step(none(), NEAR_WRAP + 3 * MIN, false).sleep);
}

// --- the LED for the side keys -----------------------------------------------------------

TEST(PaperDiyControlsLed, AnAcceptedKeyFlashesOnce) {
  PaperDiyControls c;
  EXPECT_TRUE(c.step(keyDown(), 1000, false).ledOn);
  EXPECT_TRUE(c.step(none(), 1079, false).ledOn);
  EXPECT_FALSE(c.step(none(), 1080, false).ledOn);
}

TEST(PaperDiyControlsLed, TheKeyFlashCanBeTurnedOff) {
  PaperDiyControls c;
  c.setKeyFlashEnabled(false);
  EXPECT_FALSE(c.step(keyDown(), 1000, false).ledOn);
}

TEST(PaperDiyControlsLed, AKeyWhileLockedFlashesTwiceEvenWithTheFlashOff) {
  PaperDiyControls c;
  c.setKeyFlashEnabled(false);
  lock(c, 0);
  EXPECT_TRUE(c.step(keyDown(), 1000, false).ledOn);
  EXPECT_FALSE(c.step(none(), 1080, false).ledOn);
  EXPECT_FALSE(c.step(none(), 1199, false).ledOn);
  EXPECT_TRUE(c.step(none(), 1200, false).ledOn);
  EXPECT_FALSE(c.step(none(), 1280, false).ledOn);
}

TEST(PaperDiyControlsLed, HoldAndLongMarksTick) {
  PaperDiyControls c;
  ControlsInput hold;
  hold.keyHoldReached = true;
  EXPECT_TRUE(c.step(hold, 1000, false).ledOn);
  EXPECT_FALSE(c.step(none(), 1060, false).ledOn);  // shorter than a flash
  ControlsInput longHold;
  longHold.keyLongReached = true;
  EXPECT_TRUE(c.step(longHold, 2000, false).ledOn);
}

TEST(PaperDiyControlsLed, NoTicksWhileLockedOrWithTheFlashOff) {
  PaperDiyControls locked;
  lock(locked, 0);
  ControlsInput hold;
  hold.keyHoldReached = true;
  EXPECT_FALSE(locked.step(hold, 1000, false).ledOn);

  PaperDiyControls off;
  off.setKeyFlashEnabled(false);
  EXPECT_FALSE(off.step(hold, 1000, false).ledOn);
}

TEST(PaperDiyControlsLed, TheLedIsOffWhenNothingHappens) {
  PaperDiyControls c;
  for (unsigned long t = 0; t < 10 * SEC; t += 250) EXPECT_FALSE(c.step(none(), t, false).ledOn);
}

// --- the power button ---------------------------------------------------------------------

TEST(PaperDiyControlsPower, TheLedStaysOnWhileTheButtonIsHeld) {
  PaperDiyControls c;
  EXPECT_TRUE(c.step(powerDown(), 1000, false).ledOn);
  EXPECT_TRUE(c.step(powerDown(), 2500, false).ledOn);
  EXPECT_FALSE(c.step(none(), 2600, false).ledOn);  // let go
}

TEST(PaperDiyControlsPower, HoldingToTheMarkDarkensTheLedBrieflyAndSleeps) {
  PaperDiyControls c;
  c.step(powerDown(), 1000, false);
  ControlsInput mark = powerDown();
  mark.powerHoldReached = true;
  const ControlsOutput out = c.step(mark, 4000, false);
  EXPECT_TRUE(out.sleep);
  EXPECT_FALSE(out.ledOn);  // the dark notch
  EXPECT_TRUE(c.step(powerDown(), 4150, false).ledOn);
}

TEST(PaperDiyControlsPower, TheHoldSleepsEvenWhileATransferRuns) {
  PaperDiyControls c;
  ControlsInput mark = powerDown();
  mark.powerHoldReached = true;
  EXPECT_TRUE(c.step(mark, 4000, true).sleep);
}

TEST(PaperDiyControlsPower, TheHoldSleepsWhileLockedToo) {
  PaperDiyControls c;
  lock(c, 0);
  ControlsInput mark = powerDown();
  mark.powerHoldReached = true;
  EXPECT_TRUE(c.step(mark, 4000, false).sleep);
}

TEST(PaperDiyControlsPower, AClickDoesNotSleep) {
  PaperDiyControls c;
  EXPECT_FALSE(c.step(powerClick(), 1000, false).sleep);
}

TEST(PaperDiyControlsPower, UnlockingNeverCountsAsABlockedKey) {
  PaperDiyControls c;
  lock(c, 0);
  const ControlsOutput out = c.step(powerClick(), 1000, false);  // the click that unlocks
  EXPECT_FALSE(out.maskInput);
  EXPECT_FALSE(out.ledOn);  // no double flash for the power click itself
}

TEST(PaperDiyControlsPower, AKeyInTheSameFrameAsTheUnlockClickIsAcceptedNotRefused) {
  PaperDiyControls c;
  lock(c, 0);
  ControlsInput in = powerClick();
  in.keyPressStarted = true;
  const ControlsOutput out = c.step(in, 1000, false);
  EXPECT_FALSE(out.maskInput);
  EXPECT_TRUE(out.ledOn);
  EXPECT_FALSE(c.step(none(), 1100, false).ledOn);  // one flash, not the refusal pattern
}
