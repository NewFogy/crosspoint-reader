# The PaperDIY lock, hold and LED rules are pure logic: headers only, no SDK needed.
function(add_controls_test name source)
  cmake_parse_arguments(P "" "" "DEFINES" ${ARGN})
  add_executable(${name} ${source})
  target_include_directories(${name} PRIVATE ${REPO_ROOT}/src ${REPO_ROOT}/lib/hal)
  target_compile_definitions(${name} PRIVATE ${P_DEFINES})
  target_link_libraries(${name} PRIVATE crosspoint_test_common GTest::gtest_main)
  gtest_discover_tests(${name})
endfunction()

add_controls_test(PaperDiyControlsTest PaperDiyControlsTest.cpp)
add_controls_test(LedSequencerTest LedSequencerTest.cpp)
add_controls_test(RetryGateTest RetryGateTest.cpp)
add_controls_test(PaperDiyOrientationTest PaperDiyOrientationTest.cpp)
