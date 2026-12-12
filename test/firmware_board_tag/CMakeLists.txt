# The board tag scanner is pure logic once the device macro is given, so it is built for
# the host as a PaperDIY image, with and without the "tag required" rule.
function(add_tag_test name)
  cmake_parse_arguments(P "" "" "DEFINES" ${ARGN})
  add_executable(${name} FirmwareBoardTagTest.cpp ${REPO_ROOT}/src/network/FirmwareBoardTag.cpp)
  target_include_directories(${name} PRIVATE ${REPO_ROOT}/src/network ${CMAKE_CURRENT_SOURCE_DIR}/stubs)
  target_compile_definitions(${name} PRIVATE FREEINK_DEVICE_PAPERDIY=1 ${P_DEFINES})
  target_link_libraries(${name} PRIVATE crosspoint_test_common GTest::gtest_main)
  gtest_discover_tests(${name})
endfunction()

add_tag_test(FirmwareBoardTagTest DEFINES EXPECT_REQUIRED=0)
add_tag_test(FirmwareBoardTagRequiredTest DEFINES CROSSPOINT_REQUIRE_BOARD_TAG=1 EXPECT_REQUIRED=1)
