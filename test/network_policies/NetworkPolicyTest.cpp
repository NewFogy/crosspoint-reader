#include <gtest/gtest.h>

#include "network/NetworkPolicy.h"

// EXPECT_ALLOWED is set by CMake for each build variant.
TEST(NetworkPolicy, BackgroundNetworkFollowsTheBuildFlag) {
  constexpr bool value = network_policy::backgroundNetworkAllowed();  // also proves it can be decided at compile time
  EXPECT_EQ(value, static_cast<bool>(EXPECT_ALLOWED));
}
