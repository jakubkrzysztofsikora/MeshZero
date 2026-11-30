# SPDX-License-Identifier: GPL-3.0-only
cmake_minimum_required(VERSION 3.22)
project(meshzero VERSION 0.3.0 LANGUAGES C CXX)
set(MESHZERO_BUILD_VERSION "${PROJECT_VERSION}+hardening.3")

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_C_STANDARD 11)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# The native radio also parses network input. Harden both first-party
# executables and the code they link from the static libraries.
if(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    include(CheckPIESupported)
    check_pie_supported(LANGUAGES C CXX)
    set(CMAKE_POSITION_INDEPENDENT_CODE ON)
    add_compile_options(-fstack-protector-strong
        "$<$<CONFIG:Release,RelWithDebInfo,MinSizeRel>:-D_FORTIFY_SOURCE=3>")
    add_link_options("LINKER:-z,relro,-z,now")
endif()

option(MESHZERO_SDL "Build the SDL desktop window backend (needs libsdl2-dev)" OFF)
option(MESHZERO_BUILD_UI "Build the LVGL user interface" ON)
set(MESHZERO_LVGL_VERSION "v9.3.0" CACHE STRING "LVGL release tag")
set(MESHZERO_LVGL_SHA256 "4933becfd3603b29158a5d04138139582836ef2bc17beb6c39dccda9cb0d32e7"
    CACHE STRING "SHA-256 of the LVGL release archive")

include(GNUInstallDirs)

# ---------------------------------------------------------------- protocol
file(GLOB MESHZERO_PROTO_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/proto/gen/*.c"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/proto/gen/meshtastic/*.c")
add_library(mz_proto STATIC
    ${MESHZERO_PROTO_SOURCES}
    third_party/nanopb/pb_common.c
    third_party/nanopb/pb_decode.c
    third_party/nanopb/pb_encode.c)
target_include_directories(mz_proto PUBLIC third_party/nanopb src/proto/gen)

# QR code reader, compiled from its C sources.
add_library(quirc STATIC
    third_party/quirc/decode.c
    third_party/quirc/identify.c
    third_party/quirc/quirc.c
    third_party/quirc/version_db.c)
target_include_directories(quirc PUBLIC third_party/quirc)
target_compile_options(quirc PRIVATE -w)

add_library(mz_common STATIC
    src/common/history.cpp
    src/common/proto.cpp
    src/common/qr.cpp
    src/common/util.cpp
    src/common/wmm.cpp
    src/common/wmm_gen.cpp)
target_include_directories(mz_common PUBLIC src)
target_link_libraries(mz_common PUBLIC mz_proto PRIVATE quirc m)
target_compile_options(mz_common PRIVATE -Wall -Wextra)

# ------------------------------------------------------------------ daemon
add_executable(meshzerod
    src/daemon/ble.cpp
    src/daemon/hw.cpp
    src/daemon/main.cpp)
target_link_libraries(meshzerod PRIVATE mz_common)
target_compile_options(meshzerod PRIVATE -Wall -Wextra)

# Bluetooth goes through the system's Bluetooth daemon over D-Bus, which takes
# libsystemd (libsystemd-dev). Without it the service is built without Bluetooth.
option(MESHZERO_REQUIRE_BLUETOOTH "Fail when Bluetooth support cannot be built" OFF)
find_path(MESHZERO_SDBUS_INCLUDE systemd/sd-bus.h)
find_library(MESHZERO_SDBUS_LIBRARY systemd)
if(MESHZERO_SDBUS_INCLUDE AND MESHZERO_SDBUS_LIBRARY)
    target_compile_definitions(meshzerod PRIVATE MESHZERO_BLUETOOTH=1)
    target_include_directories(meshzerod PRIVATE ${MESHZERO_SDBUS_INCLUDE})
    target_link_libraries(meshzerod PRIVATE ${MESHZERO_SDBUS_LIBRARY})
elseif(MESHZERO_REQUIRE_BLUETOOTH)
    message(FATAL_ERROR "libsystemd (libsystemd-dev) not found: cannot build Bluetooth support")
else()
    message(STATUS "libsystemd not found; building the service without Bluetooth")
endif()

# ---------------------------------------------------------------------- UI
if(MESHZERO_BUILD_UI)
    include(FetchContent)
    # SOURCE_SUBDIR names a directory without a CMakeLists.txt on purpose: the
    # sources are only downloaded, and compiled by the target below.
    FetchContent_Declare(lvgl_src
        URL "https://codeload.github.com/lvgl/lvgl/tar.gz/refs/tags/${MESHZERO_LVGL_VERSION}"
        URL_HASH "SHA256=${MESHZERO_LVGL_SHA256}"
        DOWNLOAD_EXTRACT_TIMESTAMP TRUE
        SOURCE_SUBDIR docs)
    FetchContent_MakeAvailable(lvgl_src)

    # Compile LVGL from its C sources directly so no optional backends, demos
    # or assembly variants are pulled in.
    file(GLOB_RECURSE MESHZERO_LVGL_SOURCES "${lvgl_src_SOURCE_DIR}/src/*.c")
    add_library(lvgl STATIC ${MESHZERO_LVGL_SOURCES})
    target_include_directories(lvgl PUBLIC "${lvgl_src_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/src/ui/config")
    # Map tiles need pixel data and transparency, not PNG metadata.
    target_compile_definitions(lvgl PUBLIC LV_CONF_INCLUDE_SIMPLE LODEPNG_NO_COMPILE_ANCILLARY_CHUNKS)
    target_compile_options(lvgl PRIVATE -w)

    file(GLOB MESHZERO_UI_SOURCES CONFIGURE_DEPENDS
        "${CMAKE_CURRENT_SOURCE_DIR}/src/ui/*.cpp"
        "${CMAKE_CURRENT_SOURCE_DIR}/src/ui/screens/*.cpp"
        "${CMAKE_CURRENT_SOURCE_DIR}/src/ui/fonts/*.c")
    add_executable(meshzero ${MESHZERO_UI_SOURCES})
    target_include_directories(meshzero PRIVATE src)
    find_package(Threads REQUIRED)
    target_link_libraries(meshzero PRIVATE mz_common lvgl m Threads::Threads)
    target_compile_options(meshzero PRIVATE -Wall -Wextra -Wno-missing-field-initializers)
    set(MESHZERO_FONT_SOURCE_DIR "${lvgl_src_SOURCE_DIR}/scripts/built_in_font")
    target_compile_definitions(meshzero PRIVATE
        MESHZERO_VERSION="${MESHZERO_BUILD_VERSION}"
        MESHZERO_DEV_FONT_DIR="${MESHZERO_FONT_SOURCE_DIR}"
        MESHZERO_DEV_EMOJI_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/fonts")

    if(MESHZERO_SDL)
        find_package(SDL2 REQUIRED)
        target_compile_definitions(lvgl PUBLIC MESHZERO_SDL=1)
        target_include_directories(lvgl PUBLIC ${SDL2_INCLUDE_DIRS})
        target_link_libraries(meshzero PRIVATE ${SDL2_LIBRARIES})
    endif()
endif()

# ----------------------------------------------------------------- tests
option(MESHZERO_BUILD_TESTS "Build unit tests" ON)
if(MESHZERO_BUILD_TESTS)
    enable_testing()
    add_executable(mz_tests tests/test_common.cpp)
    target_link_libraries(mz_tests PRIVATE mz_common)
    add_test(NAME common COMMAND mz_tests)

    # End-to-end proxy test; needs the reference Python client (pip install meshtastic).
    find_package(Python3 COMPONENTS Interpreter)
    if(Python3_FOUND)
        add_test(NAME service_namespace_guard COMMAND "${Python3_EXECUTABLE}"
            "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_service_start.py"
            "${CMAKE_CURRENT_SOURCE_DIR}/packaging/service-start")
        execute_process(COMMAND "${Python3_EXECUTABLE}" -c "import yaml"
            RESULT_VARIABLE _mz_no_yaml OUTPUT_QUIET ERROR_QUIET)
        if(_mz_no_yaml EQUAL 0)
            add_test(NAME radio_mac_retry COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_service_start.py"
                "${CMAKE_CURRENT_SOURCE_DIR}/packaging/service-start"
                "${CMAKE_CURRENT_SOURCE_DIR}/packaging/radio-start")
        endif()
        execute_process(COMMAND "${Python3_EXECUTABLE}" -c "import meshtastic"
            RESULT_VARIABLE _mz_no_meshtastic OUTPUT_QUIET ERROR_QUIET)
        if(_mz_no_meshtastic EQUAL 0)
            add_test(NAME proxy COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_proxy.py" "$<TARGET_FILE:meshzerod>")
            add_test(NAME hardening_proxy COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_hardening.py" "$<TARGET_FILE:meshzerod>")
            add_test(NAME hardening_unix COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_hardening.py" "$<TARGET_FILE:meshzerod>" --unix)
            set_tests_properties(hardening_unix PROPERTIES SKIP_RETURN_CODE 77)
            if(MESHZERO_SDBUS_INCLUDE AND MESHZERO_SDBUS_LIBRARY)
                add_test(NAME service_readiness COMMAND "${Python3_EXECUTABLE}"
                    "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_hardening.py" "$<TARGET_FILE:meshzerod>" --ready)
                set_tests_properties(service_readiness PROPERTIES SKIP_RETURN_CODE 77)
            endif()
        else()
            message(STATUS "Python package 'meshtastic' not found; skipping the proxy end-to-end test")
        endif()
        # The Bluetooth service, with the test in the Bluetooth daemon's place (pip install dbus-fast).
        execute_process(COMMAND "${Python3_EXECUTABLE}" -c "import meshtastic, dbus_fast"
            RESULT_VARIABLE _mz_no_dbus_fast OUTPUT_QUIET ERROR_QUIET)
        if(_mz_no_dbus_fast EQUAL 0 AND MESHZERO_SDBUS_INCLUDE AND MESHZERO_SDBUS_LIBRARY)
            add_test(NAME bluetooth COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/tests/test_bluetooth.py" "$<TARGET_FILE:meshzerod>")
            set_tests_properties(bluetooth PROPERTIES SKIP_REGULAR_EXPRESSION "no D-Bus session bus")
        endif()
    endif()
endif()

include(cmake/package.cmake OPTIONAL)
