#include <gtest/gtest.h>

#include "network/RestartPolicy.h"

// EXPECT_AVOIDED is set by CMake for each build variant.
TEST(RestartPolicy, HeapCleanupRestartsFollowTheBuildFlag) {
  constexpr bool value = restart_policy::avoidHeapCleanupRestart();  // also proves it can be decided at compile time
  EXPECT_EQ(value, static_cast<bool>(EXPECT_AVOIDED));
}
