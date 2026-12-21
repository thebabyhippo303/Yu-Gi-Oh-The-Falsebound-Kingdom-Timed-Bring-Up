# SPDX-License-Identifier: GPL-3.0-only
cmake_minimum_required(VERSION 3.25)
project(YugiohFbkGcTnrp LANGUAGES C CXX)

if(NOT EXISTS "${KAMI_HOST_DIR}/CMakeLists.txt")
  message(FATAL_ERROR "Run scripts/build_host.sh or set KAMI_HOST_DIR to the Kami-No-Shinden source")
endif()
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
include(CTest)
add_subdirectory("${KAMI_HOST_DIR}" kami)
