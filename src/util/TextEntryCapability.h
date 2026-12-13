#pragma once

// Whether the owner can type on the device itself. The on-screen keyboard is a grid: it needs a second axis
// (Left and Right keys) or a touch screen. The PaperDIY has two side keys only, so it cannot, and anything
// that needs text (a Wi-Fi password, a server address) is entered on the device web page from a phone instead.
// Source: the keyboard's key handling, src/activities/util/KeyboardEntryActivity.cpp (it reads Up, Down, Left,
// Right, Confirm and Back).

namespace text_entry {

constexpr bool canTypeOnDevice(bool hasHorizontalKeys, bool hasTouch) { return hasHorizontalKeys || hasTouch; }

}  // namespace text_entry
