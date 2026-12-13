#pragma once

// Release tag and firmware version parsing, as a pure header so it is tested on the host.
//
// Where the spellings come from (this repository, not the device):
//  - a release tag is the version in platformio.ini, with an optional leading "v"
//    (.github/workflows/release.yml strips it: version="${RELEASE_TAG#v}");
//  - a prerelease tag is that version followed by "rc" (same workflow: "${configured_version}rc");
//  - a running build reports the version, plus "-rc+<hash>" for a release candidate
//    (platformio.ini, CROSSPOINT_VERSION) or "-slim".

#include <cstddef>

namespace release_version {

struct Version {
  int major = 0;
  int minor = 0;
  int patch = 0;
  bool prerelease = false;
};

// Skips one leading "v" (the asset name has none).
inline const char* stripLeadingV(const char* text) { return (text && text[0] == 'v') ? text + 1 : text; }

namespace detail {
constexpr int MAX_DIGITS = 6;  // a component longer than this is not a version we publish

inline bool number(const char*& cursor, int* out) {
  int digits = 0;
  int value = 0;
  while (*cursor >= '0' && *cursor <= '9') {
    if (++digits > MAX_DIGITS) return false;
    value = value * 10 + (*cursor - '0');
    ++cursor;
  }
  if (digits == 0) return false;
  *out = value;
  return true;
}

inline bool dot(const char*& cursor) {
  if (*cursor != '.') return false;
  ++cursor;
  return true;
}

// After the three numbers only nothing, "-...", "+..." or "rc..." may follow.
inline bool suffix(const char* cursor, bool* prerelease) {
  if (*cursor == '\0') return true;
  if (cursor[0] == 'r' && cursor[1] == 'c') {
    // "rc" and then only digits (the tag of a prerelease: 1.2.0rc, 1.2.0rc2).
    for (const char* digit = cursor + 2; *digit != '\0'; ++digit) {
      if (*digit < '0' || *digit > '9') return false;
    }
    *prerelease = true;
    return true;
  }
  if (*cursor != '-' && *cursor != '+') return false;
  *prerelease = cursor[0] == '-' && cursor[1] == 'r' && cursor[2] == 'c';
  return true;
}
}  // namespace detail

// Reads "1.2.3" with an optional leading "v" and an optional suffix. Leaves *out alone and
// returns false for anything else.
inline bool parse(const char* text, Version* out) {
  if (!text || !out) return false;
  const char* cursor = stripLeadingV(text);
  Version found;
  const bool numbersOk = detail::number(cursor, &found.major) && detail::dot(cursor) &&
                         detail::number(cursor, &found.minor) && detail::dot(cursor) &&
                         detail::number(cursor, &found.patch);
  if (!numbersOk || !detail::suffix(cursor, &found.prerelease)) return false;
  *out = found;
  return true;
}

// True when `latest` should replace `current`. Equal numbers only count as newer when the
// running build is a prerelease, so a release candidate moves to its release.
inline bool isNewer(const Version& latest, const Version& current) {
  if (latest.major != current.major) return latest.major > current.major;
  if (latest.minor != current.minor) return latest.minor > current.minor;
  if (latest.patch != current.patch) return latest.patch > current.patch;
  return current.prerelease;
}

}  // namespace release_version
