#pragma once

#include "BatteryPolicy.h"

// When a firmware update may be installed. Writing the image takes several
// minutes of Wi-Fi and flash writes, so a nearly flat battery must not start it.
// External power overrides the limit. An unreadable battery is not a low one
// (the sleep Wi-Fi join in main.cpp treats it the same way).

namespace update_policy {

constexpr int MIN_BATTERY_PERCENT = battery_policy::LOW_BATTERY_PERCENT;

enum class Verdict { Allowed, BatteryTooLow };

constexpr Verdict canInstall(bool batteryKnown, int batteryPercent, bool externalPower) {
  if (externalPower || !batteryKnown) return Verdict::Allowed;
  return batteryPercent < MIN_BATTERY_PERCENT ? Verdict::BatteryTooLow : Verdict::Allowed;
}

}  // namespace update_policy
