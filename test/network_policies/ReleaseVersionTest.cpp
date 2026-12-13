#include <gtest/gtest.h>

#include <cstring>

#include "network/ReleaseVersion.h"

using release_version::isNewer;
using release_version::parse;
using release_version::stripLeadingV;
using release_version::Version;

namespace {
Version must(const char* text) {
  Version version{};
  EXPECT_TRUE(parse(text, &version)) << text;
  return version;
}
}  // namespace

TEST(ReleaseVersion, ParsesThreeNumbers) {
  const Version v = must("1.12.3");
  EXPECT_EQ(v.major, 1);
  EXPECT_EQ(v.minor, 12);
  EXPECT_EQ(v.patch, 3);
  EXPECT_FALSE(v.prerelease);
}

TEST(ReleaseVersion, AcceptsALeadingV) {
  const Version v = must("v2.0.1");
  EXPECT_EQ(v.major, 2);
  EXPECT_EQ(v.patch, 1);
}

TEST(ReleaseVersion, KnowsPrereleaseSpellings) {
  EXPECT_TRUE(must("1.2.0-rc+abc123").prerelease);  // a device build: the version, "-rc+", a hash
  EXPECT_TRUE(must("1.2.0rc").prerelease);          // the tag of a prerelease
  EXPECT_TRUE(must("1.2.0-rc").prerelease);
  EXPECT_FALSE(must("1.2.0-slim").prerelease);
  EXPECT_FALSE(must("1.2.0").prerelease);
}

TEST(ReleaseVersion, RefusesWhatIsNotAVersion) {
  const char* const bad[] = {"",       "abc",    "1", "1.2",     "1.2.",   "1..2",     "1.2.x",
                             "-1.2.3", "1.2.-3", "v", "vv1.2.3", " 1.2.3", "1.2.3.4x", "99999999999.0.0"};
  for (const char* text : bad) {
    Version version{7, 7, 7, true};
    EXPECT_FALSE(parse(text, &version)) << "'" << text << "'";
    EXPECT_EQ(version.major, 7) << "a refused parse must leave the result alone";
  }
  EXPECT_FALSE(parse(nullptr, nullptr));
  Version version{};
  EXPECT_FALSE(parse(nullptr, &version));
}

TEST(ReleaseVersion, ComparesNumbersNotText) {
  EXPECT_TRUE(isNewer(must("1.10.0"), must("1.9.0")));
  EXPECT_TRUE(isNewer(must("2.0.0"), must("1.99.99")));
  EXPECT_TRUE(isNewer(must("1.2.4"), must("1.2.3")));
  EXPECT_FALSE(isNewer(must("1.2.3"), must("1.2.4")));
  EXPECT_FALSE(isNewer(must("1.9.0"), must("1.10.0")));
}

TEST(ReleaseVersion, TheSameVersionIsNotNewer) { EXPECT_FALSE(isNewer(must("1.2.3"), must("1.2.3"))); }

TEST(ReleaseVersion, ARunningPrereleaseIsOlderThanItsRelease) {
  EXPECT_TRUE(isNewer(must("1.2.0"), must("1.2.0-rc+abc")));
  EXPECT_FALSE(isNewer(must("1.2.0-rc+abc"), must("1.2.0")));
  EXPECT_TRUE(isNewer(must("1.2.0rc"), must("1.2.0-rc+abc")));  // as before: an equal prerelease counts as newer
}

TEST(ReleaseVersion, StripsOneLeadingV) {
  EXPECT_STREQ(stripLeadingV("v1.2.3"), "1.2.3");
  EXPECT_STREQ(stripLeadingV("1.2.3"), "1.2.3");
  EXPECT_STREQ(stripLeadingV("vv1.2.3"), "v1.2.3");
  EXPECT_STREQ(stripLeadingV(""), "");
}

TEST(ReleaseVersion, ASixDigitNumberIsTheLargestWeRead) {
  EXPECT_TRUE(must("999999.0.0").major == 999999);
  Version version{};
  EXPECT_FALSE(parse("1000000.0.0", &version));  // seven digits
  EXPECT_FALSE(parse("1.2.1000000", &version));
}

TEST(ReleaseVersion, OnlyTheKnownSuffixShapesAreAccepted) {
  Version version{};
  EXPECT_FALSE(parse("1.2.3rcfoo", &version));  // "rc" may be followed by digits only
  EXPECT_FALSE(parse("1.2.3x", &version));
  EXPECT_TRUE(parse("1.2.3rc", &version));
  EXPECT_TRUE(parse("1.2.3rc12", &version));
  EXPECT_TRUE(parse("1.2.3-slim", &version));       // device builds add "-<name>"
  EXPECT_TRUE(parse("1.2.3-rc+abc123", &version));  // and "-rc+<hash>"
}
