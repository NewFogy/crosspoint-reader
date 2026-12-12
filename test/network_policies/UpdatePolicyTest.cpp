#include <gtest/gtest.h>

#include "network/UpdatePolicy.h"

using update_policy::canInstall;
using update_policy::MIN_BATTERY_PERCENT;
using update_policy::Verdict;

TEST(UpdatePolicy, LimitIsTwentyPercent) { EXPECT_EQ(MIN_BATTERY_PERCENT, 20); }

TEST(UpdatePolicy, LowBatteryOnBatteryIsRefused) {
  EXPECT_EQ(canInstall(true, 19, false), Verdict::BatteryTooLow);
  EXPECT_EQ(canInstall(true, 0, false), Verdict::BatteryTooLow);
}

TEST(UpdatePolicy, TheLimitItselfIsAllowed) {
  EXPECT_EQ(canInstall(true, 20, false), Verdict::Allowed);
  EXPECT_EQ(canInstall(true, 100, false), Verdict::Allowed);
}

TEST(UpdatePolicy, ExternalPowerOverridesALowBattery) {
  EXPECT_EQ(canInstall(true, 3, true), Verdict::Allowed);
  EXPECT_EQ(canInstall(true, 0, true), Verdict::Allowed);
}

TEST(UpdatePolicy, AnUnreadableBatteryIsNotALowBattery) {
  EXPECT_EQ(canInstall(false, 0, false), Verdict::Allowed);
  EXPECT_EQ(canInstall(false, 5, false), Verdict::Allowed);
}

TEST(UpdatePolicy, DecidesAtCompileTime) {
  static_assert(canInstall(true, 19, false) == Verdict::BatteryTooLow);
  static_assert(canInstall(true, 20, false) == Verdict::Allowed);
  SUCCEED();
}
