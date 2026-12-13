#include <gtest/gtest.h>

#include <cstring>
#include <string>

#include "network/UpdateLog.h"

using namespace update_log;

namespace {
std::string host(const char* url) {
  char out[64];
  hostOf(url, out, sizeof(out));
  return out;
}
}  // namespace

TEST(UpdateLog, HostIsOnlyTheHostName) {
  EXPECT_EQ(host("https://github.com/NewFogy/crosspoint-reader/releases/download/1.0.0/a.bin"), "github.com");
  EXPECT_EQ(host("http://example.org"), "example.org");
  EXPECT_EQ(host("https://objects.githubusercontent.com/x?sig=SECRET&token=ALSO"), "objects.githubusercontent.com");
}

TEST(UpdateLog, NoQueryNoTokenNoPortNoLogin) {
  EXPECT_EQ(host("https://user:pass@host.example:8443/path"), "host.example");
  EXPECT_EQ(host("https://host.example?token=SECRET"), "host.example");
  EXPECT_EQ(host("https://host.example#frag"), "host.example");
}

TEST(UpdateLog, UnreadableUrlsGiveAMarkerNotAGuess) {
  EXPECT_EQ(host(""), "(no host)");
  EXPECT_EQ(host("not a url"), "(no host)");
  EXPECT_EQ(host("https://"), "(no host)");
  char out[16];
  hostOf(nullptr, out, sizeof(out));
  EXPECT_STREQ(out, "(no host)");
}

TEST(UpdateLog, ALongHostIsCutNotOverrun) {
  char out[8];
  hostOf("https://averyveryverylonghostname.example/x", out, sizeof(out));
  EXPECT_EQ(strlen(out), 7u);
  EXPECT_EQ(std::string(out), "averyve");
}

TEST(UpdateLog, DigestsPrintAsLowerCaseHex) {
  uint8_t bytes[32];
  for (int i = 0; i < 32; ++i) bytes[i] = static_cast<uint8_t>(i * 8 + 1);
  char out[65];
  formatDigest(bytes, out);
  EXPECT_STREQ(out, "0109111921293139414951596169717981899199a1a9b1b9c1c9d1d9e1e9f1f9");
  EXPECT_EQ(strlen(out), 64u);
}
