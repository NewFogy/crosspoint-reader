#pragma once

#include <I18nKeys.h>

// The screen orientation setting as the reader's menus show and change it (Flip screen). The rule that turns the
// setting into a panel rotation and a key swap is util/PaperDiyOrientation.h; this is only the saved value.
namespace paperdiy_orientation {

// "Power button on top" or "on bottom", for the row's value.
StrId valueLabel();

// Turns the screen half a turn the other way and saves the choice. The main loop applies it within a frame.
void toggle();

}  // namespace paperdiy_orientation
