#include <gtest/gtest.h>

#include <cstring>
#include <set>
#include <string>
#include <utility>

#include "network/HotspotCredentials.h"

using namespace hotspot_credentials;

namespace {
// A scripted random source: returns the given numbers in order, then repeats the last.
struct Script {
  std::vector<uint32_t> values;
  size_t next = 0;
  uint32_t operator()() { return values[next < values.size() ? next++ : values.size() - 1]; }
};

std::string make(Script script) {
  char out[PASSWORD_LENGTH + 1];
  generatePassword(std::move(script), out);
  return out;
}
}  // namespace

TEST(HotspotCredentials, WpaNeedsAtLeastEightCharacters) { EXPECT_GE(PASSWORD_LENGTH, 8u); }

TEST(HotspotCredentials, ThePasswordIsTheRightLengthFromTheAlphabetOnly) {
  const std::string alphabet = ALPHABET;
  for (uint32_t seed = 0; seed < 200; ++seed) {
    const std::string password = make(Script{{seed * 2654435761u, seed * 40503u + 7, seed ^ 0xDEADBEEFu}});
    ASSERT_EQ(password.size(), PASSWORD_LENGTH);
    for (char c : password) EXPECT_NE(alphabet.find(c), std::string::npos) << password;
  }
}

TEST(HotspotCredentials, NoLookAlikeCharacters) {
  for (const char* banned : {"0", "O", "o", "1", "l", "I", "i"})
    EXPECT_EQ(std::strstr(ALPHABET, banned), nullptr) << banned;
}

TEST(HotspotCredentials, EveryCharacterCanComeUp) {
  // Walking the random value through 0..N-1 reaches each alphabet entry once.
  std::set<char> seen;
  const uint32_t n = static_cast<uint32_t>(std::strlen(ALPHABET));
  for (uint32_t r = 0; r < n; ++r) seen.insert(make(Script{{r}})[0]);
  EXPECT_EQ(seen.size(), n);
}

TEST(HotspotCredentials, ARandomValueThatWouldFavourSomeCharactersIsThrownAway) {
  // The top of the 32-bit range does not divide evenly by the alphabet size. Such a value must not be
  // used, or the first characters would come up a little more often. The next value is used instead.
  const uint32_t n = static_cast<uint32_t>(std::strlen(ALPHABET));
  const uint32_t limit = UINT32_MAX - (UINT32_MAX % n);  // values at or above this are biased
  ASSERT_LT(limit, UINT32_MAX);
  Script biased{{UINT32_MAX, limit, 5}};
  char out[PASSWORD_LENGTH + 1];
  generatePassword(biased, out);
  EXPECT_EQ(out[0], ALPHABET[5]);
}

TEST(HotspotCredentials, WifiQrTextFollowsTheZxingFormat) {
  // Source: https://github.com/zxing/zxing/wiki/Barcode-Contents#wi-fi-network-config-android-ios-11
  EXPECT_EQ(wifiQrText("CrossPoint-Reader", "abc23456xy"), "WIFI:T:WPA;S:CrossPoint-Reader;P:abc23456xy;;");
}

TEST(HotspotCredentials, SpecialCharactersAreEscaped) {
  EXPECT_EQ(wifiQrText("a;b,c:d\\e\"f", "p;q"), "WIFI:T:WPA;S:a\\;b\\,c\\:d\\\\e\\\"f;P:p\\;q;;");
}
