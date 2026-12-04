cmake_minimum_required(VERSION 3.16)
project(project_schrodinger VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Shared header-only protocol & domain types
add_library(schrodinger_common INTERFACE)
target_include_directories(schrodinger_common INTERFACE
  ${CMAKE_CURRENT_SOURCE_DIR}/include
)

# Linux runtime executor & C++ state engine (independent entrypoints)
add_subdirectory(runtime)
add_subdirectory(engine)

include(CTest)
if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  set(WOC_STAGE "0" CACHE STRING "Run public acceptance tests from stage 1 through N (0-5)")
  if(NOT WOC_STAGE MATCHES "^[0-5]$")
    message(FATAL_ERROR "WOC_STAGE must be a single digit from 0 to 5")
  endif()

  add_test(
    NAME starter_smoke_test
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/smoke_test.py
            --engine $<TARGET_FILE:schrodinger>
            --runtime $<TARGET_FILE:schrodinger-runtime>
            --mock-runner ${CMAKE_CURRENT_SOURCE_DIR}/protocol/mock_runner.py
            --repo-root ${CMAKE_CURRENT_SOURCE_DIR}
  )
  add_test(NAME starter_fixtures
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/fixture_tests.py)
  add_test(NAME starter_lab_cleanup
    COMMAND ${Python3_EXECUTABLE} -B ${CMAKE_CURRENT_SOURCE_DIR}/labs/overlayfs/test_cleanup.py)
  set_tests_properties(starter_smoke_test starter_fixtures starter_lab_cleanup
    PROPERTIES LABELS starter TIMEOUT 90)

  if(WOC_STAGE GREATER 0)
    foreach(stage RANGE 1 ${WOC_STAGE})
      add_test(NAME public_stage_${stage}
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/acceptance.py
                --stage ${stage} --engine $<TARGET_FILE:schrodinger>
                --runtime $<TARGET_FILE:schrodinger-runtime>)
      set_tests_properties(public_stage_${stage} PROPERTIES LABELS "public;stage${stage}" TIMEOUT 180)
    endforeach()
  endif()
endif()
