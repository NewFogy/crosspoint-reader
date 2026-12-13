#include <gtest/gtest.h>

#include "network/CorsPolicy.h"

// EXPECT_CROSS_ORIGIN is set by CMake for each build variant.
TEST(CorsPolicy, CrossOriginAccessFollowsTheBuildFlag) {
  constexpr bool value = cors_policy::allowCrossOrigin();  // also proves it can be decided at compile time
  EXPECT_EQ(value, static_cast<bool>(EXPECT_CROSS_ORIGIN));
}
