#include <gtest/gtest.h>

#include "util/BootConfirm.h"

// EXPECT_DEFERS is set by CMake for each build variant.
TEST(BootConfirm, DeferringTheConfirmationFollowsTheBuildFlag) {
  constexpr bool value = boot_confirm::defersConfirmation();  // also proves it can be decided at compile time
  EXPECT_EQ(value, static_cast<bool>(EXPECT_DEFERS));
}
