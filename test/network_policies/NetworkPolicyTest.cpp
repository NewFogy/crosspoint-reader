#include <gtest/gtest.h>

#include "network/NetworkPolicy.h"

// EXPECT_ALLOWED is set by CMake for each build variant.
TEST(NetworkPolicy, BackgroundNetworkFollowsTheBuildFlag) {
  EXPECT_EQ(network_policy::backgroundNetworkAllowed(), static_cast<bool>(EXPECT_ALLOWED));
}

TEST(NetworkPolicy, DecidesAtCompileTime) {
  constexpr bool allowed = network_policy::backgroundNetworkAllowed();
  EXPECT_EQ(allowed, static_cast<bool>(EXPECT_ALLOWED));
}
