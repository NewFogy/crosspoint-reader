# One source, several build variants: the release repo and the background-network
# switch are compile-time flags, so each value is checked in its own executable.
function(add_policy_test name source)
  cmake_parse_arguments(P "" "" "DEFINES" ${ARGN})
  add_executable(${name} ${source})
  target_include_directories(${name} PRIVATE ${REPO_ROOT}/src)
  target_compile_definitions(${name} PRIVATE ${P_DEFINES})
  target_link_libraries(${name} PRIVATE crosspoint_test_common GTest::gtest_main)
  gtest_discover_tests(${name})
endfunction()

add_policy_test(ReleaseSourceDefaultTest ReleaseSourceTest.cpp
  DEFINES "EXPECT_REPO=\"crosspoint-reader/crosspoint-reader\"")
add_policy_test(ReleaseSourceForkTest ReleaseSourceTest.cpp
  DEFINES "CROSSPOINT_RELEASE_REPO=\"Owner/some-fork\"" "EXPECT_REPO=\"Owner/some-fork\"")

add_policy_test(NetworkPolicyDefaultTest NetworkPolicyTest.cpp DEFINES EXPECT_ALLOWED=1)
add_policy_test(NetworkPolicyOffTest NetworkPolicyTest.cpp
  DEFINES CROSSPOINT_NO_BACKGROUND_NETWORK=1 EXPECT_ALLOWED=0)
add_policy_test(NetworkPolicyExplicitOnTest NetworkPolicyTest.cpp
  DEFINES CROSSPOINT_NO_BACKGROUND_NETWORK=0 EXPECT_ALLOWED=1)

add_policy_test(UpdatePolicyTest UpdatePolicyTest.cpp)

add_policy_test(BatteryPolicyTest BatteryPolicyTest.cpp)

add_policy_test(ReleaseVersionTest ReleaseVersionTest.cpp)

add_policy_test(UpdateLogTest UpdateLogTest.cpp)

add_policy_test(SyncSessionTest SyncSessionTest.cpp)

add_policy_test(SyncStartPolicyTest SyncStartPolicyTest.cpp)

add_policy_test(RestartPolicyDefaultTest RestartPolicyTest.cpp DEFINES EXPECT_AVOIDED=0)
add_policy_test(RestartPolicyAvoidedTest RestartPolicyTest.cpp
  DEFINES CROSSPOINT_AVOID_HEAP_RESTART=1 EXPECT_AVOIDED=1)
add_policy_test(RequestOriginPolicyTest RequestOriginPolicyTest.cpp)
add_policy_test(CorsPolicyDefaultTest CorsPolicyTest.cpp DEFINES EXPECT_CROSS_ORIGIN=1)
add_policy_test(CorsPolicySameOriginTest CorsPolicyTest.cpp
  DEFINES CROSSPOINT_NO_CROSS_ORIGIN=1 EXPECT_CROSS_ORIGIN=0)

add_policy_test(SleepPolicyDefaultTest SleepPolicyTest.cpp DEFINES EXPECT_LEAVES=0)
add_policy_test(SleepPolicyLeavesTest SleepPolicyTest.cpp
  DEFINES CROSSPOINT_SLEEP_LEAVES_SCREEN=1 EXPECT_LEAVES=1)

add_policy_test(ImageIntegrityDefaultTest ImageIntegrityTest.cpp DEFINES EXPECT_REQUIRED=0)
add_policy_test(ImageIntegrityRequiredTest ImageIntegrityTest.cpp
  DEFINES CROSSPOINT_REQUIRE_IMAGE_DIGEST=1 EXPECT_REQUIRED=1)

add_policy_test(BootConfirmDefaultTest BootConfirmTest.cpp DEFINES EXPECT_DEFERS=0)
add_policy_test(BootConfirmDeferredTest BootConfirmTest.cpp
  DEFINES CROSSPOINT_CONFIRM_BOOT_LATE=1 EXPECT_DEFERS=1)

add_policy_test(HotspotCredentialsTest HotspotCredentialsTest.cpp)

add_policy_test(TextEntryCapabilityTest TextEntryCapabilityTest.cpp)
