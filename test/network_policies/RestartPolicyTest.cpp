#include <gtest/gtest.h>

#include "network/RestartPolicy.h"

// EXPECT_AVOIDED is set by CMake for each build variant.
TEST(RestartPolicy, HeapCleanupRestartsFollowTheBuildFlag) {
  EXPECT_EQ(restart_policy::avoidHeapCleanupRestart(), static_cast<bool>(EXPECT_AVOIDED));
}

TEST(RestartPolicy, DecidesAtCompileTime) {
  constexpr bool avoided = restart_policy::avoidHeapCleanupRestart();
  EXPECT_EQ(avoided, static_cast<bool>(EXPECT_AVOIDED));
}
