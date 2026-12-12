#pragma once

#include <HalGPIO.h>

// Runs the PaperDIY power button, lock and status LED rules (util/PaperDiyControls.h)
// against the real input. Call once per loop, right after the input is updated.
// Returns true when the device should go to sleep now.
//
// `sleepBlocked` is true while something must not be interrupted (a transfer or an
// update): it only delays the lock timer. A power hold always sleeps.
bool paperDiyControlsStep(HalGPIO& gpio, unsigned long nowMs, bool sleepBlocked);
