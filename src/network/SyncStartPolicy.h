#pragma once

#include "BatteryPolicy.h"

// When File Transfer should ask before it starts. Wi-Fi is the biggest drain on a
// small battery, so below the same line the update uses the owner is asked first
// and may still go on. External power overrides the question. An unreadable
// battery is not a low one.

namespace sync_start_policy {

constexpr int WARN_BELOW_PERCENT = battery_policy::LOW_BATTERY_PERCENT;

enum class Advice { Start, AskFirst };

constexpr Advice adviceFor(bool batteryKnown, int batteryPercent, bool externalPower) {
  if (externalPower || !batteryKnown) return Advice::Start;
  return batteryPercent < WARN_BELOW_PERCENT ? Advice::AskFirst : Advice::Start;
}

}  // namespace sync_start_policy
