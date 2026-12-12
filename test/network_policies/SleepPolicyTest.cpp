#include <gtest/gtest.h>

#include "util/SleepPolicy.h"

// EXPECT_LEAVES is set by CMake for each build variant.
TEST(SleepPolicy, LeavingTheScreenAloneFollowsTheBuildFlag) {
  EXPECT_EQ(sleep_policy::leavesScreenAsItIs(), static_cast<bool>(EXPECT_LEAVES));
}

TEST(SleepPolicy, DecidesAtCompileTime) {
  constexpr bool leaves = sleep_policy::leavesScreenAsItIs();
  EXPECT_EQ(leaves, static_cast<bool>(EXPECT_LEAVES));
}
