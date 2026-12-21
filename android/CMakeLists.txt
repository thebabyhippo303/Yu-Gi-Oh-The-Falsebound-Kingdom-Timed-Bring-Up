# SPDX-License-Identifier: GPL-3.0-only
cmake_minimum_required(VERSION 3.25)
project(YfbkAndroidHost LANGUAGES C CXX)

if(NOT EXISTS "${KAMI_HOST_DIR}/android/CMakeLists.txt")
  message(FATAL_ERROR "Run android/build.sh or set KAMI_HOST_DIR to the Kami-No-Shinden source")
endif()
set(KAMI_JNI_SURFACE_FN "Java_org_nimbusrecomp_yfbk_GameActivity_nativeSurfaceReady" CACHE STRING "Port surface callback" FORCE)
set(KAMI_LOG_TAG "yfbk" CACHE STRING "Android log tag" FORCE)
add_subdirectory("${KAMI_HOST_DIR}/android" kami)
set_target_properties(main PROPERTIES LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
