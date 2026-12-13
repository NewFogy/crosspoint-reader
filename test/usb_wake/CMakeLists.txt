# The decision of when a USB-powered, sleeping PaperDIY wakes is pure logic in a small header.
add_executable(UsbWakeTest UsbWakeTest.cpp)
target_include_directories(UsbWakeTest PRIVATE ${REPO_ROOT}/lib/hal)
target_link_libraries(UsbWakeTest PRIVATE crosspoint_test_common GTest::gtest_main)
gtest_discover_tests(UsbWakeTest)
