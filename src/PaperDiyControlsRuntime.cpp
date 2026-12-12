#include "PaperDiyControlsRuntime.h"

#include <BoardConfig.h>
#include <HalDisplay.h>

#include "CrossPointSettings.h"
#include "activities/ActivityManager.h"
#include "util/PaperDiyControls.h"
#include "util/PaperDiyOrientation.h"

namespace {
constexpr bool BUILD_DEFAULT_POWER_TOP = PAPERDIY_FLIPPED != 0;

// Applies the owner's orientation settings: the panel turns and the side keys trade places.
// The panel and the keys start in the build default, so only a difference needs work.
void applyOrientation(HalGPIO& gpio) {
  static controls::PanelOrientation applied =
      controls::orientationFor(BUILD_DEFAULT_POWER_TOP, false, BUILD_DEFAULT_POWER_TOP);
  const controls::PanelOrientation wanted = controls::orientationFor(
      SETTINGS.paperDiyPowerTop != 0, SETTINGS.paperDiyReverseKeys != 0, BUILD_DEFAULT_POWER_TOP);
  if (wanted.swapKeys != applied.swapKeys) gpio.setKeysSwapped(wanted.swapKeys);
  if (wanted.rotation != applied.rotation) {
    display.setPanelRotation(wanted.rotation);
    activityManager.handleForcedRefresh();  // draw the whole screen again, the right way up
  }
  applied = wanted;
}
}  // namespace

bool paperDiyControlsStep(HalGPIO& gpio, const unsigned long nowMs, const bool sleepBlocked) {
  static controls::PaperDiyControls rules;

  applyOrientation(gpio);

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
  // HalGPIO remembers the level and retries a write that failed, so ask every frame.
  gpio.setStatusLed(out.ledOn);
  return out.sleep;
}
