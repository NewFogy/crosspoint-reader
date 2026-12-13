#pragma once

// When a freshly installed firmware counts as good.
//
// The Arduino core (framework-arduinoespressif32 3.3.11, cores/esp32/esp32-hal-misc.c:314-324)
// marks a new OTA image valid at the very start of boot unless the app overrides
// verifyRollbackLater(). The ESP32-S3 core libraries are built with the bootloader's app
// rollback enabled (framework-arduinoespressif32-libs/esp32s3/sdkconfig: CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y),
// so an image that is not marked valid and then resets goes back to the previous one.
//
// The PaperDIY builds ask for the late mark: the firmware marks itself valid at the end of setup()
// (after the first screen is requested, or the SD error screen is shown), so an image that crashes
// earlier reverts by itself. A crash after that point is not caught. Whether the bootloader on
// the board really reverts is UNSOURCED until it is tried on the device (first flash checklist).
//
// A build turns this on with -DCROSSPOINT_CONFIRM_BOOT_LATE=1 (the paperdiy envs do).

#ifndef CROSSPOINT_CONFIRM_BOOT_LATE
#define CROSSPOINT_CONFIRM_BOOT_LATE 0
#endif

namespace boot_confirm {

constexpr bool defersConfirmation() { return CROSSPOINT_CONFIRM_BOOT_LATE != 0; }

}  // namespace boot_confirm
