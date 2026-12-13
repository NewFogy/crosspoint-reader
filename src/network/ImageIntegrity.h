#pragma once

// Checks a downloaded firmware image against what the release says about it: its size, whether
// it fits the update slot, and its SHA-256. A pure header, so it is tested on the host.
//
// What this protects against: a wrong, damaged, cut-off or mixed-up file. It does NOT protect
// against an attacker on the network, because the digest travels over the same TLS connection
// that has no certificate check (docs/paperdiy.md, Updates). Signatures would be a later step.
//
// The digest is GitHub's own asset field, "sha256:<64 hex>" (the release JSON `digest` key;
// seen in the API response of github.com/cli/cli, 2026-12-13). A build turns on "a release
// without a digest is refused" with -DCROSSPOINT_REQUIRE_IMAGE_DIGEST=1 (the paperdiy envs do).

#include <cstddef>
#include <cstdint>
#include <cstring>

#ifndef CROSSPOINT_REQUIRE_IMAGE_DIGEST
#define CROSSPOINT_REQUIRE_IMAGE_DIGEST 0
#endif

namespace image_integrity {

constexpr bool REQUIRE_DIGEST = CROSSPOINT_REQUIRE_IMAGE_DIGEST != 0;
constexpr size_t DIGEST_BYTES = 32;

enum class Verdict { Ok, NoDigest, BadDigest, SizeMismatch, TooLarge, HashMismatch };

struct Expectation {
  bool hasDigest = false;
  bool digestMalformed = false;  // the release lists a digest, but it is not "sha256:<64 hex>"
  uint8_t digest[DIGEST_BYTES] = {};
  size_t size = 0;  // the size the release lists for the asset
};

namespace detail {
inline int hexValue(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

// True when text starts with prefix. Looks at one character at a time, so it never reads past the end of text.
inline bool hasPrefix(const char* text, const char* prefix) {
  for (; *prefix != '\0'; ++prefix, ++text) {
    if (*text != *prefix) return false;
  }
  return true;
}
}  // namespace detail

// Reads "sha256:<64 hex>" or bare "<64 hex>". Leaves `out` alone and returns false otherwise.
inline bool parseDigest(const char* text, uint8_t* out) {
  if (!text || !out) return false;
  if (detail::hasPrefix(text, "sha256:")) text += 7;  // the length of "sha256:"
  if (strlen(text) != DIGEST_BYTES * 2) return false;
  uint8_t parsed[DIGEST_BYTES];
  for (size_t i = 0; i < DIGEST_BYTES; ++i) {
    const int high = detail::hexValue(text[2 * i]);
    const int low = detail::hexValue(text[2 * i + 1]);
    if (high < 0 || low < 0) return false;
    parsed[i] = static_cast<uint8_t>(high << 4 | low);
  }
  memcpy(out, parsed, DIGEST_BYTES);
  return true;
}

// Decides after the whole stream was read and hashed, before the image is made bootable.
inline Verdict verify(const Expectation& want, size_t received, size_t slotSize, const uint8_t* computed,
                      bool requireDigest) {
  if (want.size > slotSize || received > slotSize) return Verdict::TooLarge;
  if (received != want.size) return Verdict::SizeMismatch;
  if (want.digestMalformed) return Verdict::BadDigest;  // refused even when a digest is not required
  if (!want.hasDigest) return requireDigest ? Verdict::NoDigest : Verdict::Ok;
  return memcmp(want.digest, computed, DIGEST_BYTES) == 0 ? Verdict::Ok : Verdict::HashMismatch;
}

inline const char* describe(Verdict verdict) {
  switch (verdict) {
    case Verdict::Ok:
      return "ok";
    case Verdict::NoDigest:
      return "the release lists no SHA-256";
    case Verdict::BadDigest:
      return "the release's SHA-256 is not valid";
    case Verdict::SizeMismatch:
      return "size differs from the release";
    case Verdict::TooLarge:
      return "larger than the update slot";
    case Verdict::HashMismatch:
      return "SHA-256 differs from the release";
  }
  return "unknown";
}

}  // namespace image_integrity
