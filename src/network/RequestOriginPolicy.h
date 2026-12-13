#pragma once

#include <cctype>
#include <string>
#include <string_view>

// Which web requests the device's web server answers. A page open in the phone's browser can send the
// device a request in three ways, and none of them is the owner using the device's own page:
//   1. a form or fetch POST to the device's address (it needs no permission, "CORS" only hides the answer);
//   2. a WebSocket to port 81 (CORS does not apply to WebSockets at all);
//   3. DNS rebinding: the attacker's own name is made to point at the device, so the browser treats the
//      device as that site and lets the page read every answer.
// The Host header exposes 3 (it is the attacker's name), the Origin header exposes 1 and 2, and
// Sec-Fetch-Site covers a browser that sends only that. A request with none of them is curl, a WebDAV
// client or an old tool, not a web page, and is let through. Source: the Fetch standard
// (https://fetch.spec.whatwg.org/#origin-header) and the Fetch Metadata spec
// (https://www.w3.org/TR/fetch-metadata/); a page cannot set Host, Origin or Sec-Fetch-Site itself.

namespace request_origin {

enum class Verdict { Allow, ForeignHost, ForeignOrigin, ForeignSite };

namespace detail {

inline char lower(const char c) { return static_cast<char>(std::tolower(static_cast<unsigned char>(c))); }

inline bool sameText(std::string_view a, std::string_view b) {
  if (a.size() != b.size()) return false;
  for (size_t i = 0; i < a.size(); ++i) {
    if (lower(a[i]) != lower(b[i])) return false;
  }
  return true;
}

inline bool endsWithText(std::string_view text, std::string_view tail) {
  return text.size() > tail.size() && sameText(text.substr(text.size() - tail.size()), tail);
}

// Digits and dots in four groups of one to three digits.
inline bool isDottedQuad(std::string_view name) {
  int groups = 0;
  size_t digits = 0;
  for (const char c : name) {
    if (c == '.') {
      if (digits == 0) return false;
      ++groups;
      digits = 0;
    } else if (c >= '0' && c <= '9') {
      if (++digits > 3) return false;
    } else {
      return false;
    }
  }
  return digits > 0 && groups == 3;
}

}  // namespace detail

// True for a Host header that names the device itself: its address, localhost, or a ".local" name
// (the device announces itself as crosspoint.local). A port after the name is ignored.
inline bool isDeviceHost(std::string_view hostHeader) {
  const size_t colon = hostHeader.find(':');
  const std::string_view name = hostHeader.substr(0, colon);
  if (name.empty()) return false;
  if (colon != std::string_view::npos) {
    const std::string_view port = hostHeader.substr(colon + 1);
    if (port.empty() || port.size() > 5) return false;
    for (const char c : port) {
      if (c < '0' || c > '9') return false;
    }
  }
  return detail::isDottedQuad(name) || detail::sameText(name, "localhost") || detail::endsWithText(name, ".local");
}

// stateChanging: the request is anything but GET, HEAD or OPTIONS. Empty text means the header was absent.
inline Verdict check(const bool stateChanging, std::string_view host, std::string_view origin,
                     std::string_view secFetchSite) {
  if (!host.empty() && !isDeviceHost(host)) return Verdict::ForeignHost;
  if (!origin.empty()) {
    const std::string expected = "http://" + std::string(host);
    if (host.empty() || !detail::sameText(origin, expected)) return Verdict::ForeignOrigin;
  }
  if (stateChanging && !secFetchSite.empty() && !detail::sameText(secFetchSite, "same-origin") &&
      !detail::sameText(secFetchSite, "none")) {
    return Verdict::ForeignSite;
  }
  return Verdict::Allow;
}

// An Origin header for a page the device itself served: "http://" and a device host, nothing after it.
inline bool isDeviceOrigin(std::string_view origin) {
  constexpr std::string_view scheme = "http://";
  if (origin.size() <= scheme.size() || !detail::sameText(origin.substr(0, scheme.size()), scheme)) return false;
  const std::string_view host = origin.substr(scheme.size());
  return host.find('/') == std::string_view::npos && isDeviceHost(host);
}

// The WebSocket library calls its header validator once per header, in any order, so a handshake is judged by
// its Host and Origin lines alone. Every other header passes.
inline bool handshakeHeaderAllowed(std::string_view name, std::string_view value) {
  if (detail::sameText(name, "Host")) return isDeviceHost(value);
  if (detail::sameText(name, "Origin")) return isDeviceOrigin(value);
  return true;
}

}  // namespace request_origin
