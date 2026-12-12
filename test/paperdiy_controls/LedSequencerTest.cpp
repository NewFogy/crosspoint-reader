// LedSequencer decides what a single on/off LED should do at a given time.
// Pure logic: the caller supplies the time and applies the level to the pin.
#include <gtest/gtest.h>

#include <cstdint>

#include "util/LedSequencer.h"

using controls::LedPattern;
using controls::LedSequencer;

TEST(LedSequencer, StartsOffAndIdle) {
  LedSequencer led;
  EXPECT_FALSE(led.level(0));
  EXPECT_FALSE(led.level(123456));
  EXPECT_FALSE(led.busy(0));
}

TEST(LedSequencer, FlashIsOneShortPulse) {
  LedSequencer led;
  led.play(LedPattern::Flash, 1000);
  EXPECT_TRUE(led.level(1000));
  EXPECT_TRUE(led.level(1079));
  EXPECT_FALSE(led.level(1080));
  EXPECT_FALSE(led.level(1500));
  LedSequencer again;
  again.play(LedPattern::Flash, 1000);
  EXPECT_TRUE(again.busy(1079));
  EXPECT_FALSE(again.busy(1080));
}

TEST(LedSequencer, DoubleFlashIsTwoPulsesWithAGap) {
  LedSequencer led;
  led.play(LedPattern::DoubleFlash, 0);
  EXPECT_TRUE(led.level(0));
  EXPECT_TRUE(led.level(79));
  EXPECT_FALSE(led.level(80));
  EXPECT_FALSE(led.level(199));
  EXPECT_TRUE(led.level(200));
  EXPECT_TRUE(led.level(279));
  EXPECT_FALSE(led.level(280));
  EXPECT_FALSE(led.busy(280));
}

TEST(LedSequencer, TickIsShorterThanAFlash) {
  LedSequencer led;
  led.play(LedPattern::Tick, 0);
  EXPECT_TRUE(led.level(59));
  EXPECT_FALSE(led.level(60));
}

TEST(LedSequencer, HeldKeepsTheLedOn) {
  LedSequencer led;
  led.setHeld(true);
  EXPECT_TRUE(led.level(0));
  EXPECT_TRUE(led.level(60000));
  led.setHeld(false);
  EXPECT_FALSE(led.level(60001));
}

TEST(LedSequencer, ANotchDarkensAHeldLedBriefly) {
  LedSequencer led;
  led.setHeld(true);
  led.play(LedPattern::Notch, 3000);
  EXPECT_FALSE(led.level(3000));
  EXPECT_FALSE(led.level(3149));
  EXPECT_TRUE(led.level(3150));  // back to held-on
  EXPECT_TRUE(led.level(9000));
}

TEST(LedSequencer, AFlashOverAHeldLedStaysOn) {
  LedSequencer led;
  led.setHeld(true);
  led.play(LedPattern::Flash, 0);
  EXPECT_TRUE(led.level(0));
  EXPECT_TRUE(led.level(500));
}

TEST(LedSequencer, PlayingAgainRestartsThePattern) {
  LedSequencer led;
  led.play(LedPattern::DoubleFlash, 0);
  EXPECT_FALSE(led.level(100));
  led.play(LedPattern::Flash, 100);
  EXPECT_TRUE(led.level(100));
  EXPECT_TRUE(led.level(179));
  EXPECT_FALSE(led.level(180));
}

TEST(LedSequencer, CancelStopsAPatternAtOnce) {
  LedSequencer led;
  led.play(LedPattern::DoubleFlash, 0);
  led.cancel();
  EXPECT_FALSE(led.level(10));
  EXPECT_FALSE(led.busy(10));
}

TEST(LedSequencer, WorksAcrossTheMillisWrap) {
  constexpr uint32_t NEAR_WRAP = UINT32_MAX - 39;
  LedSequencer led;
  led.play(LedPattern::Flash, NEAR_WRAP);
  EXPECT_TRUE(led.level(NEAR_WRAP + 39));  // wraps past zero
  EXPECT_FALSE(led.level(NEAR_WRAP + 80));
}

// A pattern that finished must stay finished. Elapsed time grows without limit, and a
// naive "negative means the clock went back" test would restart the pattern after
// about 24.9 days of a 32-bit millisecond clock and leave the LED stuck.
TEST(LedSequencer, AFinishedPatternStaysFinishedForWeeks) {
  LedSequencer flash;
  flash.play(LedPattern::Flash, 0);
  EXPECT_FALSE(flash.level(100));  // finished
  for (uint32_t t : {0x7FFFFFFFu, 0x80000000u, 0x80000005u, 0xFFFFFFFFu}) {
    EXPECT_FALSE(flash.level(t)) << "at " << t;
    EXPECT_FALSE(flash.busy(t)) << "at " << t;
  }
  LedSequencer notch;
  notch.setHeld(true);
  notch.play(LedPattern::Notch, 0);
  EXPECT_TRUE(notch.level(200));  // finished: back to held
  EXPECT_TRUE(notch.level(0x80000005u));
}

TEST(LedSequencer, AClockThatStepsBackDoesNotLeaveTheLedStuck) {
  LedSequencer led;
  led.play(LedPattern::Flash, 1000);
  EXPECT_FALSE(led.level(999));
  EXPECT_FALSE(led.level(5000));
}

// After 2^32 ms the clock comes back to the same value. A pattern that already finished
// must not play again then.
TEST(LedSequencer, AFinishedPatternDoesNotReplayWhenTheClockComesAround) {
  LedSequencer led;
  led.play(LedPattern::Flash, 1000);
  EXPECT_FALSE(led.level(2000));  // finished
  EXPECT_FALSE(led.level(1010));  // the same clock value as 10 ms into the pattern, 49.7 days later
}
