cmake_minimum_required(VERSION 3.15.0)

project(pyneo LANGUAGES C CXX Fortran)

option(BUILD_PYTHON "Build Python wrapper" OFF)

set(CMAKE_VERBOSE_MAKEFILE ON CACHE BOOL "ON")
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

if (SKBUILD)
  # Conda often injects rpaths already; avoid duplicate LC_RPATH entries.
  set(CMAKE_SKIP_RPATH TRUE)
endif ()

set(USER_INC_DIR "" CACHE FILEPATH "Extra include directories")
set(USER_LIB_DIR "" CACHE FILEPATH "Extra library directories")
include_directories(${USER_INC_DIR})
link_directories(${USER_LIB_DIR})

if (DEFINED ENV{CONDA_BUILD})
  include_directories("$ENV{BUILD_PREFIX}/include")
  link_directories("$ENV{BUILD_PREFIX}/lib")
endif ()

set(CMAKE_Fortran_FLAGS "${CMAKE_Fortran_FLAGS} -cpp")
if (CMAKE_Fortran_COMPILER_ID STREQUAL "GNU")
  if (CMAKE_Fortran_COMPILER_VERSION VERSION_GREATER "10.0")
    set(CMAKE_Fortran_FLAGS "${CMAKE_Fortran_FLAGS} -fallow-argument-mismatch")
  endif()
endif()

if (APPLE)
  add_definitions(-DMACOSX)
  set(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} -framework Accelerate")
endif ()
if (${CMAKE_SYSTEM_NAME} MATCHES "Linux")
  add_definitions(-DLINUX)
endif()

set(EXECUTABLE_OUTPUT_PATH ${CMAKE_CURRENT_BINARY_DIR}/build/bin)
set(LIBRARY_OUTPUT_PATH ${CMAKE_CURRENT_BINARY_DIR}/build/lib)
set(CMAKE_Fortran_MODULE_DIRECTORY ${CMAKE_BINARY_DIR}/build/modules)

add_subdirectory(NEO)

if (SKBUILD OR BUILD_PYTHON)
  add_subdirectory(python)
endif ()
