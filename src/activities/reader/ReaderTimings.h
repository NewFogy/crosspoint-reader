#pragma once

// How long the reader waits for a long press of Confirm. A pure header, so the rule is tested on
// the host (test/reader_timings).

namespace reader_timings {

// Source: upstream CrossPoint values, unchanged (src/activities/reader/ReaderUtils.h before this header).
constexpr unsigned long GO_HOME_MS = 1000;
constexpr unsigned long BOOKMARK_HOLD_MS = 400;

enum class LongPressKind { Disabled, InPlace, Sync };

// Milliseconds Confirm must be held, counted from when the reader sees it pressed; 0 means never.
//
// On the PaperDIY the two side keys are held 0.65 s before they count as Confirm at all
// (InputManager.h, TWO_BUTTON_HOLD_MS), so the owner's "long hold at 1.65 s" (SPEC-draft.md, R6, decision
// P-D10) is 0.65 s + GO_HOME_MS. Every long action there waits GO_HOME_MS, not the short in-place hold.
constexpr unsigned long longPressThresholdMs(LongPressKind kind, bool koReaderCredentials, bool twoKeyBoard) {
  switch (kind) {
    case LongPressKind::Sync:
      return koReaderCredentials ? GO_HOME_MS : 0;
    case LongPressKind::InPlace:
      return twoKeyBoard ? GO_HOME_MS : BOOKMARK_HOLD_MS;
    case LongPressKind::Disabled:
      break;
  }
  return 0;
}

}  // namespace reader_timings
