#include <gtest/gtest.h>

#include "network/RequestOriginPolicy.h"

using request_origin::check;
using request_origin::isDeviceHost;
using request_origin::Verdict;

TEST(RequestOriginHost, AcceptsTheNamesTheDeviceIsReachedBy) {
  EXPECT_TRUE(isDeviceHost("192.168.4.1"));
  EXPECT_TRUE(isDeviceHost("192.168.4.1:80"));
  EXPECT_TRUE(isDeviceHost("10.0.0.23:8080"));
  EXPECT_TRUE(isDeviceHost("crosspoint.local"));
  EXPECT_TRUE(isDeviceHost("CrossPoint.LOCAL:80"));
  EXPECT_TRUE(isDeviceHost("localhost:8080"));
  EXPECT_TRUE(isDeviceHost("127.0.0.1:8080"));
}

TEST(RequestOriginHost, RefusesAnyOtherName) {
  // A DNS rebinding page reaches the device under its own name, so the Host header is that name.
  EXPECT_FALSE(isDeviceHost("evil.example"));
  EXPECT_FALSE(isDeviceHost("evil.example:80"));
  EXPECT_FALSE(isDeviceHost("192.168.4.1.evil.example"));
  EXPECT_FALSE(isDeviceHost("crosspoint.local.evil.example"));
  EXPECT_FALSE(isDeviceHost("notlocal"));
  EXPECT_FALSE(isDeviceHost("1.2.3"));
  EXPECT_FALSE(isDeviceHost("1.2.3.4.5"));
  EXPECT_FALSE(isDeviceHost("1234.1.1.1"));
  EXPECT_FALSE(isDeviceHost("[::1]:80"));
  EXPECT_FALSE(isDeviceHost(":80"));
}

TEST(RequestOriginHost, ARequestWithNoHostHeaderIsAToolNotABrowser) {
  EXPECT_EQ(check(true, "", "", ""), Verdict::Allow);
}

TEST(RequestOriginCheck, TheDevicesOwnPageIsAllowed) {
  EXPECT_EQ(check(true, "192.168.4.1", "http://192.168.4.1", "same-origin"), Verdict::Allow);
  EXPECT_EQ(check(true, "crosspoint.local", "http://crosspoint.local", "same-origin"), Verdict::Allow);
  EXPECT_EQ(check(false, "192.168.4.1", "", "none"), Verdict::Allow);
}

TEST(RequestOriginCheck, CurlAndWebDavClientsSendNoBrowserHeaders) {
  EXPECT_EQ(check(true, "192.168.4.1", "", ""), Verdict::Allow);
  EXPECT_EQ(check(false, "192.168.4.1", "", ""), Verdict::Allow);
}

TEST(RequestOriginCheck, AForeignHostIsRefusedEvenForARead) {
  EXPECT_EQ(check(false, "evil.example", "", ""), Verdict::ForeignHost);
  EXPECT_EQ(check(true, "evil.example", "http://evil.example", "same-origin"), Verdict::ForeignHost);
}

TEST(RequestOriginCheck, AnotherSitesPostIsRefused) {
  EXPECT_EQ(check(true, "192.168.4.1", "http://evil.example", "cross-site"), Verdict::ForeignOrigin);
  EXPECT_EQ(check(true, "192.168.4.1", "null", ""), Verdict::ForeignOrigin);
  EXPECT_EQ(check(true, "192.168.4.1", "https://192.168.4.1", ""), Verdict::ForeignOrigin);
}

TEST(RequestOriginCheck, AForeignOriginIsRefusedOnAReadToo) {
  EXPECT_EQ(check(false, "192.168.4.1", "http://evil.example", ""), Verdict::ForeignOrigin);
}

TEST(RequestOriginCheck, AnOldBrowserWithOnlyFetchMetadataStillCannotPostFromAnotherSite) {
  EXPECT_EQ(check(true, "192.168.4.1", "", "cross-site"), Verdict::ForeignSite);
  EXPECT_EQ(check(true, "192.168.4.1", "", "same-site"), Verdict::ForeignSite);
  EXPECT_EQ(check(false, "192.168.4.1", "", "cross-site"),
            Verdict::Allow);  // a link or image: it cannot read the answer
}

TEST(RequestOriginCheck, TheOriginMustMatchTheHostIncludingThePort) {
  EXPECT_EQ(check(true, "192.168.4.1:80", "http://192.168.4.1:80", ""), Verdict::Allow);
  EXPECT_EQ(check(true, "192.168.4.1:8080", "http://192.168.4.1:80", ""), Verdict::ForeignOrigin);
  EXPECT_EQ(check(true, "192.168.4.1", "HTTP://192.168.4.1", ""), Verdict::Allow);
}

// A WebSocket handshake hands the server one header at a time, so each is judged alone.
TEST(RequestOriginHandshake, AcceptsTheDevicesOwnPage) {
  using request_origin::isDeviceOrigin;
  EXPECT_TRUE(isDeviceOrigin("http://192.168.4.1"));
  EXPECT_TRUE(isDeviceOrigin("http://crosspoint.local"));
  EXPECT_TRUE(isDeviceOrigin("http://127.0.0.1:8080"));
}

TEST(RequestOriginHandshake, RefusesAnotherSiteAndOddForms) {
  using request_origin::isDeviceOrigin;
  EXPECT_FALSE(isDeviceOrigin("http://evil.example"));
  EXPECT_FALSE(isDeviceOrigin("null"));
  EXPECT_FALSE(isDeviceOrigin("https://192.168.4.1"));
  EXPECT_FALSE(isDeviceOrigin("http://192.168.4.1/path"));
  EXPECT_FALSE(isDeviceOrigin("http://"));
  EXPECT_FALSE(isDeviceOrigin("192.168.4.1"));
}

TEST(RequestOriginHandshake, JudgesOneHeaderAtATime) {
  using request_origin::handshakeHeaderAllowed;
  EXPECT_TRUE(handshakeHeaderAllowed("Host", "192.168.4.1:81"));
  EXPECT_FALSE(handshakeHeaderAllowed("host", "evil.example:81"));
  EXPECT_TRUE(handshakeHeaderAllowed("Origin", "http://192.168.4.1"));
  EXPECT_FALSE(handshakeHeaderAllowed("ORIGIN", "http://evil.example"));
  EXPECT_TRUE(handshakeHeaderAllowed("User-Agent", "anything at all"));
}
