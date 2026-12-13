#pragma once

// The password of the Create Hotspot network, made fresh for each session, and the text a phone camera
// reads from the Wi-Fi QR code. Pure, so it is tested on the host.
//
// Why: the hotspot used to be an open network. The web page now edits Wi-Fi and sync passwords over plain
// HTTP, so anyone in range could read them. WPA2 with a password shown only on the device's screen keeps
// that to the person holding the device. The QR code carries the password, so joining stays one scan.

#include <cstddef>
#include <cstdint>
#include <string>

namespace hotspot_credentials {

// Source: a WPA2-PSK passphrase is 8 to 63 characters (IEEE 802.11i; ESP-IDF softAP refuses a password
// shorter than 8). Ten characters from 31 symbols is about 49 bits, which is plenty for a hotspot that lives for
// a few minutes next to its owner. The length and alphabet are our choice.
constexpr size_t PASSWORD_LENGTH = 10;
// Lower-case letters and digits without look-alikes: no 0 o 1 l i (the password is typed on a phone).
constexpr char ALPHABET[] = "abcdefghjkmnpqrstuvwxyz23456789";

// `next32` returns random 32-bit numbers (the hardware source on the device). A number that would favour the
// first characters (the range does not divide evenly) is thrown away and the next one is used.
template <typename Random>
void generatePassword(Random&& next32, char (&out)[PASSWORD_LENGTH + 1]) {
  const uint32_t symbols = static_cast<uint32_t>(sizeof(ALPHABET) - 1);
  const uint32_t limit = UINT32_MAX - (UINT32_MAX % symbols);
  for (size_t i = 0; i < PASSWORD_LENGTH; ++i) {
    uint32_t r = next32();
    while (r >= limit) r = next32();
    out[i] = ALPHABET[r % symbols];
  }
  out[PASSWORD_LENGTH] = '\0';
}

// The text of a Wi-Fi QR code. Source:
// https://github.com/zxing/zxing/wiki/Barcode-Contents#wi-fi-network-config-android-ios-11 (a backslash, semicolon,
// comma, colon or quote in a value is escaped with a backslash).
inline std::string escapeQrValue(const std::string& value) {
  std::string out;
  for (const char c : value) {
    const bool special = c == '\\' || c == ';' || c == ',' || c == ':' || c == '"';
    if (special) out += '\\';
    out += c;
  }
  return out;
}

inline std::string wifiQrText(const std::string& ssid, const std::string& password) {
  return "WIFI:T:WPA;S:" + escapeQrValue(ssid) + ";P:" + escapeQrValue(password) + ";;";
}

}  // namespace hotspot_credentials
