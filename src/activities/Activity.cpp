#include "Activity.h"

#include <HalGPIO.h>
#include <HalPowerManager.h>
#include <I18n.h>
#include <Memory.h>

#include "ActivityManager.h"
#include "network/SyncStartPolicy.h"
#include "network/WifiSelectionActivity.h"
#include "util/ConfirmationActivity.h"

void Activity::onEnter() { LOG_DBG("ACT", "Entering activity: %s", name.c_str()); }

void Activity::onExit() { LOG_DBG("ACT", "Exiting activity: %s", name.c_str()); }

void Activity::requestUpdate(bool immediate) { activityManager.requestUpdate(immediate); }

void Activity::requestUpdateAndWait() { activityManager.requestUpdateAndWait(); }

void Activity::onGoHome(HomeMenuItem item) { activityManager.goHome(item); }

void Activity::onSelectBook(const std::string& path) { activityManager.goToReader(path); }

void Activity::startActivityForResult(std::unique_ptr<Activity>&& activity, ActivityResultHandler resultHandler) {
  this->resultHandler = std::move(resultHandler);
  activityManager.pushActivity(std::move(activity));
}

void Activity::startWifiSelectionForResult(ActivityResultHandler handler, const bool autoConnect) {
  const auto declined = [](const ActivityResultHandler& done) {
    ActivityResult cancelled;
    cancelled.isCancelled = true;
    done(cancelled);
  };
  auto wifi = makeUniqueNoThrow<WifiSelectionActivity>(renderer, mappedInput, autoConnect);
  if (!wifi) {
    LOG_ERR("ACT", "OOM: Wi-Fi selection");
    declined(handler);
    return;
  }
  uint16_t battery = 0;
  const bool batteryKnown = powerManager.readBatteryPercentage(battery);
  if (sync_start_policy::adviceFor(batteryKnown, battery, gpio.isUsbConnected()) == sync_start_policy::Advice::Start) {
    startActivityForResult(std::move(wifi), std::move(handler));
    return;
  }
  auto confirmation = makeUniqueNoThrow<ConfirmationActivity>(renderer, mappedInput, tr(STR_LOW_BATTERY_SYNC_HEADING),
                                                              tr(STR_LOW_BATTERY_WIFI_BODY));
  if (!confirmation) {
    LOG_ERR("ACT", "OOM: low-battery confirmation");
    startActivityForResult(std::move(wifi), std::move(handler));
    return;
  }
  // The Wi-Fi screen is built before the question so that it exists when the answer comes. The
  // handler is shared by the answer and, if the owner goes on, the Wi-Fi screen.
  auto shared = std::make_shared<ActivityResultHandler>(std::move(handler));
  auto waiting = std::make_shared<std::unique_ptr<Activity>>(std::move(wifi));
  startActivityForResult(std::move(confirmation), [this, shared, waiting, declined](const ActivityResult& answer) {
    if (answer.isCancelled) {
      declined(*shared);
      return;
    }
    startActivityForResult(std::move(*waiting), *shared);
  });
}

void Activity::setResult(ActivityResult&& result) { this->result = std::move(result); }

void Activity::finish() { activityManager.popActivity(); }
