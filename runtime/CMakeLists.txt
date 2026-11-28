add_executable(schrodinger-runtime
  src/main.cpp
)

target_link_libraries(schrodinger-runtime PRIVATE schrodinger_common)
