#include "PaperDiyOrientationSettings.h"

#include "CrossPointSettings.h"

namespace paperdiy_orientation {

StrId valueLabel() {
  return SETTINGS.paperDiyPowerTop != 0 ? StrId::STR_POWER_BUTTON_TOP : StrId::STR_POWER_BUTTON_BOTTOM;
}

void toggle() {
  SETTINGS.paperDiyPowerTop = SETTINGS.paperDiyPowerTop != 0 ? 0 : 1;
  SETTINGS.saveToFile();
}

}  // namespace paperdiy_orientation
