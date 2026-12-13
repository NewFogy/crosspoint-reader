#pragma once
#include "activities/Activity.h"

// Sleep without drawing: the panel keeps the page that was on it (see util/SleepPolicy.h).
// Leaving the previous activity still runs its onExit, so reading progress is saved.
class LeaveScreenSleepActivity final : public Activity {
 public:
  explicit LeaveScreenSleepActivity(GfxRenderer& renderer, MappedInputManager& mappedInput)
      : Activity("LeaveScreenSleep", renderer, mappedInput) {}
};
