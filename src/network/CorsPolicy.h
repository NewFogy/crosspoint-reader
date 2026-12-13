#pragma once

// Whether web pages from other sites may call the device's web server.
//
// Upstream CrossPoint answers every request with `Access-Control-Allow-Origin: *` so outside web apps can use
// the HTTP API (src/network/CrossPointWebServer.cpp). That lets any page open in the phone's browser on the
// same Wi-Fi READ the device's files and settings. The pages the device serves itself are same-origin and need
// none of it, so the PaperDIY turns it off.
//
// This is only half of the protection. CORS hides answers; it does not stop a page from SENDING a form post
// or opening a WebSocket. That is refused by src/network/RequestOriginPolicy.h (Host, Origin and
// Sec-Fetch-Site checks), tested in test/web_origin_e2e.py.
//
// A build turns this off with -DCROSSPOINT_NO_CROSS_ORIGIN=1 (the paperdiy envs do).

#ifndef CROSSPOINT_NO_CROSS_ORIGIN
#define CROSSPOINT_NO_CROSS_ORIGIN 0
#endif

namespace cors_policy {

constexpr bool allowCrossOrigin() { return CROSSPOINT_NO_CROSS_ORIGIN == 0; }

}  // namespace cors_policy
