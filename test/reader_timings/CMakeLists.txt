# The reader's long-press timing rule is pure logic in a small header.
add_executable(ReaderTimingsTest ReaderTimingsTest.cpp)
target_include_directories(ReaderTimingsTest PRIVATE ${REPO_ROOT}/src)
target_link_libraries(ReaderTimingsTest PRIVATE crosspoint_test_common GTest::gtest_main)
gtest_discover_tests(ReaderTimingsTest)
