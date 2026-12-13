#include <gtest/gtest.h>

#include <cstring>
#include <set>
#include <string>

#include "network/ImageIntegrity.h"

using namespace image_integrity;

namespace {
constexpr const char* HEX_A = "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f";

Expectation expect(const char* digestText, size_t size) {
  Expectation e;
  e.size = size;
  e.hasDigest = parseDigest(digestText, e.digest);
  return e;
}

Expectation expectBad(const char* digestText, size_t size) {
  Expectation e = expect(digestText, size);
  e.digestMalformed = *digestText != '\0' && !e.hasDigest;
  return e;
}

void bytes(uint8_t (&out)[DIGEST_BYTES]) {
  for (size_t i = 0; i < DIGEST_BYTES; ++i) out[i] = static_cast<uint8_t>(i);
}
}  // namespace

TEST(ImageIntegrity, RequireFlagFollowsTheBuild) { EXPECT_EQ(REQUIRE_DIGEST, static_cast<bool>(EXPECT_REQUIRED)); }

TEST(ImageIntegrity, ParsesGitHubsSpelling) {
  uint8_t out[DIGEST_BYTES] = {};
  ASSERT_TRUE(parseDigest((std::string("sha256:") + HEX_A).c_str(), out));
  uint8_t want[DIGEST_BYTES];
  bytes(want);
  EXPECT_EQ(0, memcmp(out, want, DIGEST_BYTES));
}

TEST(ImageIntegrity, ParsesBareHexInEitherCase) {
  uint8_t lower[DIGEST_BYTES] = {};
  uint8_t upper[DIGEST_BYTES] = {};
  ASSERT_TRUE(parseDigest(HEX_A, lower));
  std::string loud = HEX_A;
  for (auto& c : loud) c = static_cast<char>(toupper(c));
  ASSERT_TRUE(parseDigest(loud.c_str(), upper));
  EXPECT_EQ(0, memcmp(lower, upper, DIGEST_BYTES));
}

TEST(ImageIntegrity, RefusesWhatIsNotADigest) {
  uint8_t out[DIGEST_BYTES];
  memset(out, 0x5A, sizeof(out));
  const char* const bad[] = {"",
                             "sha256:",
                             "sha256:00",
                             "sha1:000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
                             "md5:000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
                             "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1",    // 63 chars
                             "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f0",  // 65 chars
                             "00010203040506070809g0b0c0d0e0f101112131415161718191a1b1c1d1e1f"};
  for (const char* text : bad) EXPECT_FALSE(parseDigest(text, out)) << text;
  EXPECT_FALSE(parseDigest(nullptr, out));
  EXPECT_FALSE(parseDigest(HEX_A, nullptr));
  EXPECT_EQ(out[0], 0x5A) << "a refused parse must leave the result alone";
}

TEST(ImageIntegrity, AGoodImagePasses) {
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  EXPECT_EQ(verify(expect(HEX_A, 1000), 1000, 4096, got, true), Verdict::Ok);
}

TEST(ImageIntegrity, ACutOffOrLongStreamIsRefused) {
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  EXPECT_EQ(verify(expect(HEX_A, 1000), 999, 4096, got, true), Verdict::SizeMismatch);
  EXPECT_EQ(verify(expect(HEX_A, 1000), 1001, 4096, got, true), Verdict::SizeMismatch);
  EXPECT_EQ(verify(expect(HEX_A, 1000), 0, 4096, got, true), Verdict::SizeMismatch);
}

TEST(ImageIntegrity, AnImageBiggerThanTheSlotIsRefusedFirst) {
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  EXPECT_EQ(verify(expect(HEX_A, 5000), 5000, 4096, got, true), Verdict::TooLarge);
  EXPECT_EQ(verify(expect(HEX_A, 4096), 4096, 4096, got, true), Verdict::Ok);
}

TEST(ImageIntegrity, MoreBytesThanTheSlotHoldsIsTooLargeEvenWhenTheListedSizeFits) {
  // The release lists 1000 bytes but the stream was longer than the slot: refuse as too large, not just "different".
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  EXPECT_EQ(verify(expect(HEX_A, 1000), 5000, 4096, got, true), Verdict::TooLarge);
}

TEST(ImageIntegrity, ADigestThatIsPresentButNotValidIsRefusedWhetherOrNotOneIsRequired) {
  // A release that lists something we cannot read as a hash is not the same as a release that lists none.
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  Expectation e = expectBad("sha256:not-a-hash", 1000);
  EXPECT_EQ(verify(e, 1000, 4096, got, true), Verdict::BadDigest);
  EXPECT_EQ(verify(e, 1000, 4096, got, false), Verdict::BadDigest);
}

TEST(ImageIntegrity, ADifferentHashIsRefused) {
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  got[31] ^= 1;
  EXPECT_EQ(verify(expect(HEX_A, 1000), 1000, 4096, got, true), Verdict::HashMismatch);
}

TEST(ImageIntegrity, NoPublishedHashIsRefusedOnlyWhenRequired) {
  uint8_t got[DIGEST_BYTES];
  bytes(got);
  const Expectation none = expect("", 1000);
  EXPECT_EQ(verify(none, 1000, 4096, got, true), Verdict::NoDigest);
  EXPECT_EQ(verify(none, 1000, 4096, got, false), Verdict::Ok);
  EXPECT_EQ(verify(none, 999, 4096, got, false), Verdict::SizeMismatch);  // the size check still applies
}

TEST(ImageIntegrity, EveryVerdictHasAReadableName) {
  std::set<std::string> names;
  for (Verdict v : {Verdict::Ok, Verdict::NoDigest, Verdict::BadDigest, Verdict::SizeMismatch, Verdict::TooLarge,
                    Verdict::HashMismatch}) {
    EXPECT_TRUE(names.insert(describe(v)).second) << "two verdicts share a name";
    EXPECT_STRNE(describe(v), "unknown");
  }
}
