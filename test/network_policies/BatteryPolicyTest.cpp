#include <gtest/gtest.h>

#include "network/BatteryPolicy.h"
#include "network/SyncStartPolicy.h"
#include "network/UpdatePolicy.h"

// The owner's line is 20% (SPEC-draft.md, R2 and R4). Both rules read it from one place, so they cannot disagree:
// an update refused at 19% and a Wi-Fi session that asks at 19% are the same decision.
TEST(BatteryPolicy, TheLineIsTwentyPercent) { EXPECT_EQ(battery_policy::LOW_BATTERY_PERCENT, 20); }

TEST(BatteryPolicy, UpdatesAndSyncsDecideAtTheSameCharge) {
  for (int percent = 0; percent <= 100; ++percent) {
    const bool updateRefused = update_policy::canInstall(true, percent, false) == update_policy::Verdict::BatteryTooLow;
    const bool syncAsks = sync_start_policy::adviceFor(true, percent, false) == sync_start_policy::Advice::AskFirst;
    EXPECT_EQ(updateRefused, syncAsks) << percent << "%";
  }
}
