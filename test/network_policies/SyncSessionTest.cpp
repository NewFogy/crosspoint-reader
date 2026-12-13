#include <gtest/gtest.h>

#include <cstdint>

#include "network/SyncSession.h"

namespace {
constexpr uint32_t MINUTE = 60UL * 1000UL;
constexpr uint32_t LIMIT = 5UL * MINUTE;
}  // namespace

TEST(SyncSession, DefaultLimitIsFiveMinutes) {
  EXPECT_EQ(SyncSession::DEFAULT_IDLE_LIMIT_MS, LIMIT);
  EXPECT_EQ(SyncSession().idleLimitMs(), LIMIT);
}

TEST(SyncSession, NotExpiredBeforeItStarts) {
  const SyncSession session;
  EXPECT_FALSE(session.expired(10 * LIMIT));
}

TEST(SyncSession, ExpiresExactlyAtTheLimit) {
  SyncSession session;
  session.start(1000);
  EXPECT_FALSE(session.expired(1000 + LIMIT - 1));
  EXPECT_TRUE(session.expired(1000 + LIMIT));
  EXPECT_TRUE(session.expired(1000 + LIMIT + 1));
}

TEST(SyncSession, ActivityRestartsTheClock) {
  SyncSession session;
  session.start(0);
  session.noteActivity(LIMIT - 10);
  EXPECT_FALSE(session.expired(LIMIT + 5000));
  EXPECT_TRUE(session.expired(2 * LIMIT - 10));
}

TEST(SyncSession, AnOlderReportDoesNotShortenTheSession) {
  SyncSession session;
  session.start(0);
  session.noteActivity(100000);
  session.noteActivity(50000);
  EXPECT_EQ(session.remainingMs(100000), LIMIT);
}

TEST(SyncSession, DoesNotExpireWhileATransferRunsWithinTheBusyCap) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 1000);
  EXPECT_FALSE(session.expired(5 * LIMIT));  // 25 minutes: far past the idle limit, inside the cap
  EXPECT_TRUE(session.busy());
}

TEST(SyncSession, IdleTimeRestartsWhenTheTransferEnds) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 1000);
  const uint32_t finished = 3 * LIMIT;
  session.setBusy(false, finished);
  EXPECT_FALSE(session.expired(finished + LIMIT - 1));
  EXPECT_TRUE(session.expired(finished + LIMIT));
}

TEST(SyncSession, StartingAgainClearsBusy) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 10);
  session.start(5000);
  EXPECT_FALSE(session.busy());
  EXPECT_TRUE(session.expired(5000 + LIMIT));
}

TEST(SyncSession, RemainingTimeCountsDown) {
  SyncSession session;
  session.start(0);
  EXPECT_EQ(session.remainingMs(0), LIMIT);
  EXPECT_EQ(session.remainingMs(60000), LIMIT - 60000);
  EXPECT_EQ(session.remainingMs(LIMIT), 0u);
  EXPECT_EQ(session.remainingMs(LIMIT + 99), 0u);
}

TEST(SyncSession, ZeroLimitDisablesTheTimeout) {
  SyncSession session(0);
  session.start(0);
  EXPECT_FALSE(session.expired(UINT32_MAX));
}

TEST(SyncSession, ACustomLimitIsHonoured) {
  SyncSession session(2000);
  session.start(0);
  EXPECT_FALSE(session.expired(1999));
  EXPECT_TRUE(session.expired(2000));
}

TEST(SyncSession, SurvivesTheClockWrappingAround) {
  SyncSession session;
  const uint32_t nearWrap = UINT32_MAX - 1000;
  session.start(nearWrap);
  EXPECT_FALSE(session.expired(nearWrap + LIMIT - 1));  // wraps past zero
  EXPECT_TRUE(session.expired(nearWrap + LIMIT));
  session.noteActivity(nearWrap + 5000);  // newer, across the wrap
  EXPECT_FALSE(session.expired(nearWrap + LIMIT));
  EXPECT_TRUE(session.expired(nearWrap + 5000 + LIMIT));
}

TEST(SyncSession, CallsBeforeStartDoNothing) {
  SyncSession session;
  session.setBusy(true, 5);
  session.noteActivity(5);
  EXPECT_FALSE(session.busy());
  EXPECT_FALSE(session.expired(10 * LIMIT));
}

// A transfer keeps the session alive, but not for ever: a client that trickles data would hold the
// radio on. The cap counts from when the transfer started.
TEST(SyncSession, ABusyPeriodHasAnAbsoluteCap) {
  EXPECT_EQ(SyncSession::BUSY_LIMIT_MS, 30UL * 60UL * 1000UL);
  SyncSession session;
  session.start(0);
  session.setBusy(true, 1000);
  EXPECT_FALSE(session.expired(1000 + SyncSession::BUSY_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(1000 + SyncSession::BUSY_LIMIT_MS));
}

TEST(SyncSession, TheCapRestartsWithEachNewBusyPeriod) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 0);
  session.setBusy(false, 10UL * MINUTE);
  session.setBusy(true, 20UL * MINUTE);
  EXPECT_FALSE(session.expired(20UL * MINUTE + SyncSession::BUSY_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(20UL * MINUTE + SyncSession::BUSY_LIMIT_MS));
}

TEST(SyncSession, MarkingBusyTwiceDoesNotRestartTheCap) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 100);
  session.setBusy(true, 5UL * MINUTE);  // the next chunk says "busy" again
  EXPECT_TRUE(session.expired(100 + SyncSession::BUSY_LIMIT_MS));
}

TEST(SyncSession, TheCapIsWrapSafe) {
  SyncSession session;
  const uint32_t nearWrap = UINT32_MAX - 1000;
  session.start(nearWrap);
  session.setBusy(true, nearWrap);
  EXPECT_FALSE(session.expired(nearWrap + SyncSession::BUSY_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(nearWrap + SyncSession::BUSY_LIMIT_MS));
}

TEST(SyncSession, NoCapWhenTheIdleLimitIsOff) {
  // A build that turns the timeout off (0) keeps meaning "never end by itself".
  SyncSession session(0);
  session.start(0);
  session.setBusy(true, 0);
  EXPECT_FALSE(session.expired(10 * SyncSession::BUSY_LIMIT_MS));
}

TEST(SyncSession, TheLimitLeftFollowsTheCap) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 0);
  EXPECT_EQ(session.remainingMs(SyncSession::BUSY_LIMIT_MS - 5000), 5000u);
  EXPECT_EQ(session.remainingMs(SyncSession::BUSY_LIMIT_MS), 0u);
}

// A page left open can keep asking the device for its status for ever, and each request counts as activity. The
// session therefore also has a ceiling that no activity and no transfer can move: the radio is on for at most this
// long per session.
TEST(SyncSession, AnySessionEndsAtTheCeilingEvenWithConstantActivity) {
  EXPECT_EQ(SyncSession::SESSION_LIMIT_MS, 60UL * MINUTE);
  SyncSession session;
  session.start(0);
  for (uint32_t t = 0; t < SyncSession::SESSION_LIMIT_MS; t += MINUTE) session.noteActivity(t);
  session.noteActivity(SyncSession::SESSION_LIMIT_MS - 1);
  EXPECT_FALSE(session.expired(SyncSession::SESSION_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(SyncSession::SESSION_LIMIT_MS));
}

TEST(SyncSession, ATransferDoesNotMoveTheCeiling) {
  SyncSession session;
  session.start(0);
  session.setBusy(true, 50UL * MINUTE);  // a new busy period near the end
  EXPECT_FALSE(session.expired(SyncSession::SESSION_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(SyncSession::SESSION_LIMIT_MS));
}

TEST(SyncSession, TheCeilingCountsFromTheStartOfTheSession) {
  SyncSession session;
  session.start(1000);
  session.noteActivity(1000 + SyncSession::SESSION_LIMIT_MS - 10);  // keeps the idle limit out of the way
  EXPECT_FALSE(session.expired(1000 + SyncSession::SESSION_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(1000 + SyncSession::SESSION_LIMIT_MS));
}

TEST(SyncSession, TheCeilingIsWrapSafe) {
  SyncSession session;
  const uint32_t nearWrap = UINT32_MAX - 1000;
  session.start(nearWrap);
  session.noteActivity(nearWrap + SyncSession::SESSION_LIMIT_MS - 10);
  EXPECT_FALSE(session.expired(nearWrap + SyncSession::SESSION_LIMIT_MS - 1));
  EXPECT_TRUE(session.expired(nearWrap + SyncSession::SESSION_LIMIT_MS));
}

TEST(SyncSession, NoCeilingWhenTheIdleLimitIsOff) {
  SyncSession session(0);
  session.start(0);
  EXPECT_FALSE(session.expired(10 * SyncSession::SESSION_LIMIT_MS));
}

TEST(SyncSession, TheTimeLeftNeverPassesTheCeiling) {
  SyncSession session;
  session.start(0);
  session.noteActivity(SyncSession::SESSION_LIMIT_MS - 2000);
  EXPECT_EQ(session.remainingMs(SyncSession::SESSION_LIMIT_MS - 2000), 2000u);
}
