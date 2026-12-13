#include <gtest/gtest.h>

#include "util/SleepPolicy.h"

// EXPECT_LEAVES is set by CMake for each build variant.
TEST(SleepPolicy, LeavingTheScreenAloneFollowsTheBuildFlag) {
  constexpr bool value = sleep_policy::leavesScreenAsItIs();  // also proves it can be decided at compile time
  EXPECT_EQ(value, static_cast<bool>(EXPECT_LEAVES));
}
