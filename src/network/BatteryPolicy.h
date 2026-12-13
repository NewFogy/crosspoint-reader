#pragma once

// The one battery line the PaperDIY uses for every "is it safe to use a lot of power" decision: an update is
// refused below it (UpdatePolicy.h) and a Wi-Fi session asks first below it (SyncStartPolicy.h). One number, so
// the two rules cannot disagree.

namespace battery_policy {

// Source: owner spec R2 and R4 (SPEC-draft.md): 20% on a 140 mAh battery.
constexpr int LOW_BATTERY_PERCENT = 20;

}  // namespace battery_policy
