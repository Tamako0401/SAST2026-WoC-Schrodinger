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

# Starter smoke test via CTest
enable_testing()
find_package(Python3 COMPONENTS Interpreter)
if(Python3_FOUND)
  add_test(
    NAME starter_smoke_test
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/smoke_test.py
            --engine $<TARGET_FILE:schrodinger>
            --runtime $<TARGET_FILE:schrodinger-runtime>
            --mock-runner ${CMAKE_CURRENT_SOURCE_DIR}/protocol/mock_runner.py
            --repo-root ${CMAKE_CURRENT_SOURCE_DIR}
  )
endif()
