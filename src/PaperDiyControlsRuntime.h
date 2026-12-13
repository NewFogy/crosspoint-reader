#pragma once

#include <GfxRenderer.h>
#include <HalGPIO.h>

// Runs the PaperDIY power button, lock and status LED rules (util/PaperDiyControls.h)
// against the real input. Call once per loop, right after the input is updated.
// Returns true when the device should go to sleep now.
//
// `sleepBlocked` is true while something must not be interrupted (a transfer or an
// update): it only delays the lock timer. A power hold always sleeps.
bool paperDiyControlsStep(HalGPIO& gpio, GfxRenderer& renderer, unsigned long nowMs, bool sleepBlocked);

// Puts the saved screen orientation (panel turn and key swap) in place once at start-up, right after the display is
// set up and before the first screen is drawn, so a turned screen does not flash the other way up first.
void paperDiyApplyOrientationAtBoot(HalGPIO& gpio);
