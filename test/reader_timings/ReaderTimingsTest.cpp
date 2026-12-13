#include <gtest/gtest.h>

#include "activities/reader/ReaderTimings.h"

using reader_timings::LongPressKind;
using reader_timings::longPressThresholdMs;

TEST(ReaderTimings, TheHomeHoldIsOneSecond) { EXPECT_EQ(reader_timings::GO_HOME_MS, 1000u); }

TEST(ReaderTimings, ADisabledLongPressNeverFires) {
  for (bool twoKey : {false, true}) {
    EXPECT_EQ(longPressThresholdMs(LongPressKind::Disabled, true, twoKey), 0u);
    EXPECT_EQ(longPressThresholdMs(LongPressKind::Disabled, false, twoKey), 0u);
  }
}

TEST(ReaderTimings, OtherBoardsKeepTheShortHoldForInPlaceActions) {
  EXPECT_EQ(longPressThresholdMs(LongPressKind::InPlace, false, false), reader_timings::BOOKMARK_HOLD_MS);
}

// SPEC-draft.md R6: the bottom key's long hold is 1.65 s from the press. The side keys already count
// 0.65 s before the reader sees the press, so the reader waits 1.0 s more, not 0.4 s.
TEST(ReaderTimings, TheTwoKeyBoardWaitsForTheLongHold) {
  EXPECT_EQ(longPressThresholdMs(LongPressKind::InPlace, false, true), reader_timings::GO_HOME_MS);
  EXPECT_EQ(longPressThresholdMs(LongPressKind::InPlace, true, true), reader_timings::GO_HOME_MS);
}

TEST(ReaderTimings, SyncNeedsCredentialsOnEveryBoard) {
  for (bool twoKey : {false, true}) {
    EXPECT_EQ(longPressThresholdMs(LongPressKind::Sync, false, twoKey), 0u);
    EXPECT_EQ(longPressThresholdMs(LongPressKind::Sync, true, twoKey), reader_timings::GO_HOME_MS);
  }
}
