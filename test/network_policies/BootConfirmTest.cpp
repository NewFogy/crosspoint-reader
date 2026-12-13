#include <gtest/gtest.h>

#include "util/BootConfirm.h"

// EXPECT_DEFERS is set by CMake for each build variant.
TEST(BootConfirm, DeferringTheConfirmationFollowsTheBuildFlag) {
  EXPECT_EQ(boot_confirm::defersConfirmation(), static_cast<bool>(EXPECT_DEFERS));
}

TEST(BootConfirm, DecidesAtCompileTime) {
  constexpr bool defers = boot_confirm::defersConfirmation();
  EXPECT_EQ(defers, static_cast<bool>(EXPECT_DEFERS));
}
