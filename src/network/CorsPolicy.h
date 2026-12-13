#pragma once

// Whether web pages from other sites may call the device's web server.
//
// Upstream CrossPoint answers every request with `Access-Control-Allow-Origin: *` so outside web apps can use
// the HTTP API (src/network/CrossPointWebServer.cpp). That also lets any page open in the phone's browser on the
// same Wi-Fi read the device's files and settings and call its upload and delete routes. The pages the device
// serves itself are same-origin and need none of it, so the PaperDIY turns it off
// (SPEC-draft.md, R2: the radio is only open for what the owner started, and only for the owner's own pages).
//
// A build turns this off with -DCROSSPOINT_NO_CROSS_ORIGIN=1 (the paperdiy envs do).

#ifndef CROSSPOINT_NO_CROSS_ORIGIN
#define CROSSPOINT_NO_CROSS_ORIGIN 0
#endif

namespace cors_policy {

constexpr bool allowCrossOrigin() { return CROSSPOINT_NO_CROSS_ORIGIN == 0; }

}  // namespace cors_policy
