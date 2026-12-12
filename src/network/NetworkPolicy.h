#pragma once

// Whether the firmware may switch Wi-Fi on by itself, without the owner opening a
// network screen. On a small battery every join costs real charge, so a build can
// turn it off with -DCROSSPOINT_NO_BACKGROUND_NETWORK=1: the join that runs on the
// way into sleep (plugin delivery, queued reading-position sync) is then skipped.

namespace network_policy {

constexpr bool backgroundNetworkAllowed() {
#if defined(CROSSPOINT_NO_BACKGROUND_NETWORK) && CROSSPOINT_NO_BACKGROUND_NETWORK
  return false;
#else
  return true;
#endif
}

}  // namespace network_policy
