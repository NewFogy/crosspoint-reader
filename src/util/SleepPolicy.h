#pragma once

// Whether sleep draws a screen.
//
// Upstream draws a sleep picture (dark, cover, custom image, ...) before the panel powers
// down. The PaperDIY owner wants no sleep screen: the page that was showing stays on the
// panel (PLAN.md P-D1, 2026-12-12). That is safe because an e-paper panel keeps its image
// with no power; this is the property e-paper is chosen for (SPEC-draft.md, Constraints,
// and the M5Stack PaperDIY product description). Nothing is rendered after the sleep
// starts, which also saves a full-screen refresh and its battery cost.
//
// A build turns this on with -DCROSSPOINT_SLEEP_LEAVES_SCREEN=1 (the paperdiy envs do).

#ifndef CROSSPOINT_SLEEP_LEAVES_SCREEN
#define CROSSPOINT_SLEEP_LEAVES_SCREEN 0
#endif

namespace sleep_policy {

constexpr bool leavesScreenAsItIs() { return CROSSPOINT_SLEEP_LEAVES_SCREEN != 0; }

}  // namespace sleep_policy
