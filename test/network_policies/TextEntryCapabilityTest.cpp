#include <gtest/gtest.h>

#include "util/TextEntryCapability.h"

using text_entry::canTypeOnDevice;

// The on-screen keyboard is a grid: it needs a second axis (Left and Right keys) or a touch screen.
TEST(TextEntryCapability, TheTwoKeyBoardCannotType) { EXPECT_FALSE(canTypeOnDevice(false, false)); }

TEST(TextEntryCapability, LeftAndRightKeysCanType) { EXPECT_TRUE(canTypeOnDevice(true, false)); }

TEST(TextEntryCapability, ATouchScreenCanType) { EXPECT_TRUE(canTypeOnDevice(false, true)); }

TEST(TextEntryCapability, BothCanType) { EXPECT_TRUE(canTypeOnDevice(true, true)); }
