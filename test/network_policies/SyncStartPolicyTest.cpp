// When File Transfer should ask before it starts. Pure logic.
#include <gtest/gtest.h>

#include "network/SyncStartPolicy.h"
#include "network/UpdatePolicy.h"

using sync_start_policy::Advice;
using sync_start_policy::adviceFor;

TEST(SyncStartPolicy, ASoundBatteryStartsAtOnce) {
  EXPECT_EQ(adviceFor(true, 100, false), Advice::Start);
  EXPECT_EQ(adviceFor(true, 60, false), Advice::Start);
  EXPECT_EQ(adviceFor(true, 20, false), Advice::Start);  // exactly at the line is fine
}

TEST(SyncStartPolicy, ALowBatteryAsksFirst) {
  EXPECT_EQ(adviceFor(true, 19, false), Advice::AskFirst);
  EXPECT_EQ(adviceFor(true, 5, false), Advice::AskFirst);
  EXPECT_EQ(adviceFor(true, 0, false), Advice::AskFirst);
}

TEST(SyncStartPolicy, UsbPowerNeverAsks) {
  EXPECT_EQ(adviceFor(true, 0, true), Advice::Start);
  EXPECT_EQ(adviceFor(true, 19, true), Advice::Start);
}

TEST(SyncStartPolicy, AnUnreadableBatteryIsNotALowOne) {
  EXPECT_EQ(adviceFor(false, 0, false), Advice::Start);
  EXPECT_EQ(adviceFor(false, 5, false), Advice::Start);
}

TEST(SyncStartPolicy, UsesTheSameLineAsUpdates) {
  // One number for "low", so a sync warning and an update refusal never disagree.
  EXPECT_EQ(sync_start_policy::WARN_BELOW_PERCENT, update_policy::MIN_BATTERY_PERCENT);
  EXPECT_EQ(sync_start_policy::WARN_BELOW_PERCENT, 20);
}

TEST(SyncStartPolicy, IsUsableAtCompileTime) {
  static_assert(adviceFor(true, 10, false) == Advice::AskFirst);
  static_assert(adviceFor(true, 10, true) == Advice::Start);
  SUCCEED();
}
