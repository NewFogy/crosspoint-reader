#include <gtest/gtest.h>

#include <cstddef>
#include <iterator>
#include <string>

#include "network/ReleaseSource.h"

namespace {
// Takes the array by reference, so no array-to-pointer conversion is involved.
template <std::size_t N>
std::string text(const char (&chars)[N]) {
  return std::string(std::begin(chars), std::end(chars) - 1);
}
}  // namespace

// EXPECT_REPO is set by CMake for each build variant.
TEST(ReleaseSource, RepoMatchesTheBuildFlag) { EXPECT_EQ(text(release_source::REPO), EXPECT_REPO); }

TEST(ReleaseSource, LatestReleaseUrlPointsAtTheRepo) {
  EXPECT_EQ(text(release_source::LATEST_RELEASE_URL),
            std::string("https://api.github.com/repos/") + EXPECT_REPO + "/releases/latest");
}

TEST(ReleaseSource, UrlIsHttps) { EXPECT_EQ(text(release_source::LATEST_RELEASE_URL).rfind("https://", 0), 0u); }
