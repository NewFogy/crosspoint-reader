#include "PaperDiyControlsRuntime.h"

#include <BoardConfig.h>
#include <GfxRenderer.h>
#include <HalDisplay.h>
#include <Logging.h>

#include "CrossPointSettings.h"
#include "activities/ActivityManager.h"
#include "activities/RenderLock.h"
#include "util/PaperDiyControls.h"
#include "util/PaperDiyOrientation.h"

namespace {
constexpr bool BUILD_DEFAULT_POWER_TOP = PAPERDIY_FLIPPED != 0;

// What the panel and the keys are set to now. They start in the build default, so only a difference needs work.
controls::PanelOrientation applied = controls::orientationFor(BUILD_DEFAULT_POWER_TOP, false, BUILD_DEFAULT_POWER_TOP);

controls::PanelOrientation wantedOrientation() {
  return controls::orientationFor(SETTINGS.paperDiyPowerTop != 0, SETTINGS.paperDiyReverseKeys != 0,
                                  BUILD_DEFAULT_POWER_TOP);
}

// Applies a change the owner made while the device runs: the panel turns, the side keys trade places, and the
// screen is drawn again the right way up.
void applyOrientationChange(HalGPIO& gpio, GfxRenderer& renderer) {
  const controls::PanelOrientation wanted = wantedOrientation();
  if (wanted.swapKeys != applied.swapKeys) gpio.setKeysSwapped(wanted.swapKeys);
  if (wanted.rotation != applied.rotation) {
    {
      RenderLock lock;  // the render task pushes frames under this lock; do not turn the panel mid-push
      display.setPanelRotation(wanted.rotation);
    }
    // Draw the whole screen again, the right way up. Only the reader redraws by itself; on any
    // other screen the picture already in the frame buffer is pushed again.
    if (!activityManager.handleForcedRefresh()) {
      RenderLock lock;
      renderer.displayBuffer(HalDisplay::HALF_REFRESH);
    }
  }
  applied = wanted;
}
}  // namespace

void paperDiyApplyOrientationAtBoot(HalGPIO& gpio) {
  if (!BoardConfig::isPaperDiy()) return;
  const controls::PanelOrientation wanted = wantedOrientation();
  if (wanted.swapKeys != applied.swapKeys) gpio.setKeysSwapped(wanted.swapKeys);
  if (wanted.rotation != applied.rotation) display.setPanelRotation(wanted.rotation);  // nothing is drawn yet
  applied = wanted;
}

bool paperDiyControlsStep(HalGPIO& gpio, GfxRenderer& renderer, const unsigned long nowMs, const bool sleepBlocked) {
  static controls::PaperDiyControls rules;

  applyOrientationChange(gpio, renderer);
  rules.setKeyFlashEnabled(SETTINGS.paperDiyKeyFlash != 0);

  controls::ControlsInput in;
  in.powerClicked = gpio.wasPowerClicked();
  in.powerDown = gpio.isPowerButtonDown();
  in.powerHoldReached = gpio.takePowerHoldReached();
  const HalGPIO::KeyFeedback keys = gpio.takeSideKeyFeedback();
  in.keyPressStarted = keys.pressStarted;
  in.keyHoldReached = keys.holdReached;
  in.keyLongReached = keys.longReached;

  const controls::ControlsOutput out = rules.step(in, nowMs, sleepBlocked);
  gpio.setInputMasked(out.maskInput);
  static bool wasMasked = false;
  if (out.maskInput != wasMasked) {
    wasMasked = out.maskInput;
    LOG_INF("CTRL", "Controls %s", wasMasked ? "locked" : "unlocked");
  }
  // HalGPIO remembers the level and retries a write that failed, so ask every frame.
  gpio.setStatusLed(out.ledOn);
  return out.sleep;
}
