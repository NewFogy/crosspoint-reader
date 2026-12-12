// The board-tag scanner decides whether a firmware image may be installed on this board.
// Built for the host as a PaperDIY image. The image bytes below are made up: a tag is the
// text "CROSSPOINT-BOARD-V1:<board>;" somewhere in the stream.
#include <gtest/gtest.h>

#include <cstdint>
#include <string>
#include <vector>

#include "FirmwareBoardTag.h"

using board_tag::Scanner;
using board_tag::Verdict;

namespace {
std::vector<uint8_t> bytes(const std::string& text) { return std::vector<uint8_t>(text.begin(), text.end()); }

std::vector<uint8_t> image(const std::string& tag) {
  std::string body(300, '\x07');
  body += tag;
  body += std::string(500, '\x11');
  return bytes(body);
}

Scanner scanned(const std::vector<uint8_t>& data, size_t chunk = 0) {
  Scanner scanner;
  if (chunk == 0) chunk = data.size();
  for (size_t at = 0; at < data.size(); at += chunk) {
    scanner.feed(data.data() + at, std::min(chunk, data.size() - at));
  }
  return scanner;
}

constexpr bool REQUIRED = EXPECT_REQUIRED != 0;
}  // namespace

TEST(BoardTag, ThisBoardsOwnTagIsAMatch) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:paperdiy;"));
  EXPECT_TRUE(s.matched());
  EXPECT_FALSE(s.mismatch());
  EXPECT_EQ(s.verdict(), Verdict::Accept);
}

TEST(BoardTag, AnotherBoardsTagIsAMismatch) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:papermono;"));
  EXPECT_TRUE(s.mismatch());
  EXPECT_FALSE(s.matched());
  EXPECT_STREQ(s.foundName(), "papermono");
  EXPECT_EQ(s.verdict(), Verdict::WrongBoard);
}

TEST(BoardTag, ANameThatOnlyStartsLikeOursIsAMismatch) {
  EXPECT_TRUE(scanned(image("CROSSPOINT-BOARD-V1:paperdiy2;")).mismatch());
  EXPECT_TRUE(scanned(image("CROSSPOINT-BOARD-V1:paperdi;")).mismatch());
}

TEST(BoardTag, AnImageWithNoTagIsUntagged) {
  const Scanner s = scanned(image("nothing to see"));
  EXPECT_FALSE(s.matched());
  EXPECT_FALSE(s.mismatch());
  EXPECT_EQ(s.verdict(/*requireTag=*/true), Verdict::Untagged);
  EXPECT_EQ(s.verdict(/*requireTag=*/false), Verdict::Accept);
}

TEST(BoardTag, AMismatchIsRefusedWhetherOrNotATagIsRequired) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:x4;"));
  EXPECT_EQ(s.verdict(true), Verdict::WrongBoard);
  EXPECT_EQ(s.verdict(false), Verdict::WrongBoard);
}

TEST(BoardTag, AMatchIsAcceptedWhetherOrNotATagIsRequired) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:paperdiy;"));
  EXPECT_EQ(s.verdict(true), Verdict::Accept);
  EXPECT_EQ(s.verdict(false), Verdict::Accept);
}

TEST(BoardTag, TheBuildDecidesWhetherATagIsRequired) {
  EXPECT_EQ(board_tag::REQUIRE_TAG, REQUIRED);
  const Scanner untagged = scanned(image("nothing"));
  EXPECT_EQ(untagged.verdict(), REQUIRED ? Verdict::Untagged : Verdict::Accept);
}

TEST(BoardTag, TheTagIsFoundWhereverTheChunksSplit) {
  const auto data = image("CROSSPOINT-BOARD-V1:paperdiy;");
  for (size_t chunk : {1u, 2u, 3u, 7u, 19u, 20u, 21u, 64u, 255u}) {
    const Scanner s = scanned(data, chunk);
    EXPECT_TRUE(s.matched()) << "chunk " << chunk;
    EXPECT_FALSE(s.mismatch()) << "chunk " << chunk;
  }
  const auto other = image("CROSSPOINT-BOARD-V1:sticky;");
  for (size_t chunk : {1u, 5u, 20u, 21u, 100u}) {
    EXPECT_TRUE(scanned(other, chunk).mismatch()) << "chunk " << chunk;
  }
}

TEST(BoardTag, ARunOfBytesThatLooksLikeTheStartOfATagIsNotATag) {
  // The first letter of the tag repeated, then the real tag: the scanner must not lose its place.
  const Scanner s = scanned(image("CCROSSPOINT-BOARD-V1:paperdiy;"));
  EXPECT_TRUE(s.matched());
  const Scanner broken = scanned(image("CROSSPOINT-BOARD-V1paperdiy;"));
  EXPECT_FALSE(broken.matched());
  EXPECT_FALSE(broken.mismatch());
}

TEST(BoardTag, AnOverlongOrBinaryNameIsAChanceCollisionNotATag) {
  const Scanner overlong = scanned(image("CROSSPOINT-BOARD-V1:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa;"));
  EXPECT_FALSE(overlong.mismatch());
  const Scanner binary = scanned(image(std::string("CROSSPOINT-BOARD-V1:ab\x01") + "cd;"));
  EXPECT_FALSE(binary.mismatch());
  EXPECT_FALSE(binary.matched());
}

TEST(BoardTag, AMatchFollowedLaterByAMismatchIsStillRefused) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:paperdiy; CROSSPOINT-BOARD-V1:papermono;"));
  EXPECT_TRUE(s.mismatch());
  EXPECT_EQ(s.verdict(), Verdict::WrongBoard);
}

// An update asks for its verdict while the download may still be incomplete or have failed; a
// missing tag only means "untagged" once the whole image arrived and was written.
TEST(BoardTag, AnIncompleteStreamIsNeverCalledUntagged) {
  const Scanner s = scanned(image("nothing"));
  EXPECT_EQ(s.verdictAfter(/*fetchOk=*/false, /*flashOk=*/true, /*requireTag=*/true), Verdict::Accept);
  EXPECT_EQ(s.verdictAfter(true, /*flashOk=*/false, true), Verdict::Accept);
  EXPECT_EQ(s.verdictAfter(true, true, true), Verdict::Untagged);
  EXPECT_EQ(s.verdictAfter(true, true, false), Verdict::Accept);
}

TEST(BoardTag, AMismatchIsRefusedEvenWhenTheStreamFailed) {
  const Scanner s = scanned(image("CROSSPOINT-BOARD-V1:x4;"));
  EXPECT_EQ(s.verdictAfter(false, false, true), Verdict::WrongBoard);
}

TEST(BoardTag, TheDefaultRuleIsTheBuildsRule) {
  const Scanner s = scanned(image("nothing"));
  EXPECT_EQ(s.verdictAfter(true, true), REQUIRED ? Verdict::Untagged : Verdict::Accept);
}

TEST(BoardTag, TheTagTextSaysWhatWasFound) {
  EXPECT_STREQ(scanned(image("nothing")).tagText(), "no board tag");
  EXPECT_STREQ(scanned(image("CROSSPOINT-BOARD-V1:paperdiy;")).tagText(), "this board");
  EXPECT_STREQ(scanned(image("CROSSPOINT-BOARD-V1:sticky;")).tagText(), "sticky");
}

TEST(BoardTag, TheNeedleIsOurOwnTag) {
  EXPECT_STREQ(board_tag::TAG, "CROSSPOINT-BOARD-V1:paperdiy;");
  EXPECT_EQ(std::string(board_tag::boardName(), board_tag::boardNameLen()), "paperdiy");
}
