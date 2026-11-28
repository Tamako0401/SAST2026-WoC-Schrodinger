add_executable(schrodinger
  src/main.cpp
)

target_link_libraries(schrodinger PRIVATE schrodinger_common)
