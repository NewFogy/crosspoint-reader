#pragma once

#include <cstddef>
#include <cstdint>

// Board-identity tag embedded in every CrossPoint image, plus a streaming
// scanner the firmware update paths use to reject an image built for a
// different board before it can boot and drive another device's pins. All the
// S3 boards (sticky, x4pro, papermono, ...) share a chip_id, so the existing
// esp_image_header chip check cannot tell them apart.
//
// The tag is "CROSSPOINT-BOARD-V1:<board>;" stored once in .rodata — the
// scanner's needle references the same array, so a CrossPoint image contains
// exactly one occurrence. A tag naming a DIFFERENT board is always refused.
// Whether an image with NO tag (other projects, forks, older releases) is allowed
// is a build choice: upstream boards allow it, the PaperDIY builds refuse it
// (-DCROSSPOINT_REQUIRE_BOARD_TAG=1, see platformio.ini and the spec, R4).

#ifndef CROSSPOINT_REQUIRE_BOARD_TAG
#define CROSSPOINT_REQUIRE_BOARD_TAG 0
#endif

namespace board_tag {

// True when this build refuses an image that carries no board tag.
constexpr bool REQUIRE_TAG = CROSSPOINT_REQUIRE_BOARD_TAG != 0;

enum class Verdict { Accept, WrongBoard, Untagged };

// Full tag: magic prefix + board name + ';'.
extern const char TAG[];

// Board name of the running firmware (pointer into TAG; not null-terminated at
// the name boundary — always pair with boardNameLen()).
const char* boardName();
size_t boardNameLen();

// Incremental scanner: feed every byte of a candidate image in stream order,
// then check mismatch(). State persists across feed() calls, so chunk
// boundaries splitting the tag are handled.
class Scanner {
 public:
  void feed(const uint8_t* data, size_t len);
  // True once a tag naming a different board has been seen. Valid mid-stream:
  // callers may abort a download as soon as this turns true.
  bool mismatch() const { return mismatchFound; }
  // Board name from the offending tag, for logging (empty until mismatch()).
  const char* foundName() const { return mismatchFound ? captured : ""; }
  // True once this board's own tag has been seen.
  bool matched() const { return matchFound; }
  // What the scan found, for a log line: the other board's name, "this board", or
  // "no board tag".
  const char* tagText() const {
    if (mismatchFound) return captured;
    return matchFound ? "this board" : "no board tag";
  }
  // The verdict for an update that may have stopped early: a missing tag only counts
  // once the whole image arrived (fetchOk) and was written (flashOk). A mismatch is
  // refused whenever it was seen.
  Verdict verdictAfter(bool fetchOk, bool flashOk, bool requireTag = REQUIRE_TAG) const {
    return verdict(requireTag && fetchOk && flashOk);
  }
  // The decision, valid only after the WHOLE image was fed (an untagged image looks
  // the same as one whose tag has not arrived yet). A mismatch is refused always; a
  // missing tag is refused only when requireTag is set.
  Verdict verdict(bool requireTag = REQUIRE_TAG) const {
    if (mismatchFound) return Verdict::WrongBoard;
    if (requireTag && !matchFound) return Verdict::Untagged;
    return Verdict::Accept;
  }

 private:
  static constexpr size_t MAX_NAME = 23;
  char captured[MAX_NAME + 1] = {0};
  size_t nameLen = 0;
  size_t magicMatched = 0;
  bool capturing = false;
  bool mismatchFound = false;
  bool matchFound = false;
};

}  // namespace board_tag
