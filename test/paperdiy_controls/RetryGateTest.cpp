// RetryGate spaces out the retries of an action that keeps failing, so a bad bus is
// not hammered on every loop pass. Pure logic.
#include <gtest/gtest.h>

#include <cstdint>

#include "util/RetryGate.h"

using controls::RetryGate;

TEST(RetryGate, AllowsTheFirstTry) {
  RetryGate gate(100);
  EXPECT_TRUE(gate.allowed(0));
  EXPECT_TRUE(gate.allowed(123456));
}

TEST(RetryGate, WaitsTheDelayAfterAFailure) {
  RetryGate gate(100);
  gate.failed(1000);
  EXPECT_FALSE(gate.allowed(1000));
  EXPECT_FALSE(gate.allowed(1099));
  EXPECT_TRUE(gate.allowed(1100));
  EXPECT_TRUE(gate.allowed(5000));
}

TEST(RetryGate, AnotherFailureWaitsAgain) {
  RetryGate gate(100);
  gate.failed(1000);
  EXPECT_TRUE(gate.allowed(1100));
  gate.failed(1100);
  EXPECT_FALSE(gate.allowed(1199));
  EXPECT_TRUE(gate.allowed(1200));
}

TEST(RetryGate, SuccessOpensTheGateAtOnce) {
  RetryGate gate(100);
  gate.failed(1000);
  gate.succeeded();
  EXPECT_TRUE(gate.allowed(1001));
}

TEST(RetryGate, WorksAcrossTheMillisWrap) {
  RetryGate gate(100);
  gate.failed(UINT32_MAX - 20);
  EXPECT_FALSE(gate.allowed(UINT32_MAX));
  EXPECT_FALSE(gate.allowed(50));  // 71 ms later, past zero
  EXPECT_TRUE(gate.allowed(80));   // 101 ms later
}

TEST(RetryGate, AGateThatNeverFailedStaysOpenAfterAGreatDeal) {
  RetryGate gate(100);
  gate.failed(0);
  gate.succeeded();
  EXPECT_TRUE(gate.allowed(0x80000005u));
}
