#pragma once

// Where the firmware looks for its own updates. A fork sets
// -DCROSSPOINT_RELEASE_REPO=\"<owner>/<repo>\" in its build flags.
#ifndef CROSSPOINT_RELEASE_REPO
#define CROSSPOINT_RELEASE_REPO "crosspoint-reader/crosspoint-reader"
#endif

namespace release_source {

constexpr char REPO[] = CROSSPOINT_RELEASE_REPO;
constexpr char LATEST_RELEASE_URL[] = "https://api.github.com/repos/" CROSSPOINT_RELEASE_REPO "/releases/latest";

}  // namespace release_source
