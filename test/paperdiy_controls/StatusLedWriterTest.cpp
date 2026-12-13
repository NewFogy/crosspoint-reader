// StatusLedWriter: writes the LED level only when it changes, and spaces out retries of a failed write.
#include <gtest/gtest.h>

#include <cstdint>

#include "StatusLedWriter.h"

using controls::StatusLedWriter;

namespace {
struct FakeLed {
  int writes = 0;
  bool lastWritten = false;
  bool failing = false;
  bool operator()(bool on) {
    ++writes;
    if (failing) return false;
    lastWritten = on;
    return true;
  }
};
}  // namespace

TEST(StatusLedWriter, TheFirstCallAlwaysWritesEvenForOff) {
  // A LED left on by an earlier run must go out at boot.
  StatusLedWriter led;
  FakeLed pin;
  EXPECT_TRUE(led.set(false, 0, pin));
  EXPECT_EQ(pin.writes, 1);
  EXPECT_FALSE(pin.lastWritten);
}

TEST(StatusLedWriter, AnUnchangedLevelIsNotWrittenAgain) {
  StatusLedWriter led;
  FakeLed pin;
  led.set(true, 0, pin);
  EXPECT_TRUE(led.set(true, 10, pin));
  EXPECT_TRUE(led.set(true, 20, pin));
  EXPECT_EQ(pin.writes, 1);
}

TEST(StatusLedWriter, AChangedLevelIsWritten) {
  StatusLedWriter led;
  FakeLed pin;
  led.set(true, 0, pin);
  EXPECT_TRUE(led.set(false, 10, pin));
  EXPECT_EQ(pin.writes, 2);
  EXPECT_FALSE(pin.lastWritten);
}

TEST(StatusLedWriter, AFailedWriteReportsFalseAndIsNotRememberedAsDone) {
  StatusLedWriter led;
  FakeLed pin;
  pin.failing = true;
  EXPECT_FALSE(led.set(true, 0, pin));
  pin.failing = false;
  EXPECT_TRUE(led.set(true, StatusLedWriter::RETRY_MS, pin));
  EXPECT_TRUE(pin.lastWritten);
}

TEST(StatusLedWriter, ARetryWaitsTheNamedDelay) {
  StatusLedWriter led;
  FakeLed pin;
  pin.failing = true;
  led.set(true, 1000, pin);
  EXPECT_EQ(pin.writes, 1);
  EXPECT_FALSE(led.set(true, 1000 + StatusLedWriter::RETRY_MS - 1, pin));
  EXPECT_EQ(pin.writes, 1) << "no write inside the wait";
  led.set(true, 1000 + StatusLedWriter::RETRY_MS, pin);
  EXPECT_EQ(pin.writes, 2);
}

TEST(StatusLedWriter, AWriteThatWorksEndsTheWait) {
  StatusLedWriter led;
  FakeLed pin;
  pin.failing = true;
  led.set(true, 0, pin);
  pin.failing = false;
  EXPECT_TRUE(led.set(true, StatusLedWriter::RETRY_MS, pin));
  EXPECT_TRUE(led.set(false, StatusLedWriter::RETRY_MS + 1, pin)) << "a new level is not held back by an old failure";
}
