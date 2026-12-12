# The PaperDIY lock, hold and LED rules are pure logic. They build on the SDK's
# LedSequencer, which is header-only, so the SDK include folder is all they need.
function(add_controls_test name source)
  cmake_parse_arguments(P "" "" "DEFINES" ${ARGN})
  add_executable(${name} ${source})
  target_include_directories(${name} PRIVATE
    ${REPO_ROOT}/src
    ${REPO_ROOT}/freeink-sdk/libs/hardware/InputManager/include
    ${REPO_ROOT}/freeink-sdk/libs/hardware/BoardConfig/include)
  target_compile_definitions(${name} PRIVATE ${P_DEFINES})
  target_link_libraries(${name} PRIVATE crosspoint_test_common GTest::gtest_main)
  gtest_discover_tests(${name})
endfunction()

add_controls_test(PaperDiyControlsTest PaperDiyControlsTest.cpp)
add_controls_test(LedSequencerTest LedSequencerTest.cpp)
