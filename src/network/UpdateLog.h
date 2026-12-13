#pragma once

// Small text helpers for the update log block (OtaUpdater, FirmwareFlasher), kept pure so the
// log can say where an image came from without ever printing a token or a login.

#include <cstddef>
#include <cstdint>
#include <cstring>

namespace update_log {

constexpr const char* NO_HOST = "(no host)";

// Writes only the host name of an http(s) URL into out (cut to fit): no login, port, path,
// query or fragment, which is where tokens and signatures travel.
inline void hostOf(const char* url, char* out, size_t outSize) {
  if (!out || outSize == 0) return;
  out[0] = '\0';
  const char* cursor = url;
  if (cursor && strncmp(cursor, "https://", 8) == 0) {
    cursor += 8;
  } else if (cursor && strncmp(cursor, "http://", 7) == 0) {
    cursor += 7;
  } else {
    cursor = nullptr;
  }
  if (cursor) {
    const size_t authorityLength = strcspn(cursor, "/?#");
    const char* login = static_cast<const char*>(memchr(cursor, '@', authorityLength));
    if (login) cursor = login + 1;
    size_t length = strcspn(cursor, "/?#:");
    if (length > 0 && memchr(cursor, ' ', length) == nullptr) {
      if (length > outSize - 1) length = outSize - 1;
      memcpy(out, cursor, length);
      out[length] = '\0';
    }
  }
  if (out[0] == '\0') {
    strncpy(out, NO_HOST, outSize - 1);
    out[outSize - 1] = '\0';
  }
}

// 32 bytes as 64 lower-case hex characters plus the end mark.
inline void formatDigest(const uint8_t* bytes, char* out) {
  static const char DIGITS[] = "0123456789abcdef";
  for (size_t i = 0; i < 32; ++i) {
    out[2 * i] = DIGITS[bytes[i] >> 4];
    out[2 * i + 1] = DIGITS[bytes[i] & 0x0F];
  }
  out[64] = '\0';
}

}  // namespace update_log
