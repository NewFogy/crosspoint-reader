#include "PaperDiyControlsRuntime.h"

#include "util/PaperDiyControls.h"

bool paperDiyControlsStep(HalGPIO& gpio, const unsigned long nowMs, const bool sleepBlocked) {
  static controls::PaperDiyControls rules;
  static bool ledLevel = false;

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
  if (out.ledOn != ledLevel) {
    ledLevel = out.ledOn;
    gpio.setStatusLed(ledLevel);
  }
  return out.sleep;
}
