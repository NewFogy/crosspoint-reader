#include "PaperDiyControlsRuntime.h"

#include "util/PaperDiyControls.h"

bool paperDiyControlsStep(HalGPIO& gpio, const unsigned long nowMs, const bool sleepBlocked) {
  static controls::PaperDiyControls rules;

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
