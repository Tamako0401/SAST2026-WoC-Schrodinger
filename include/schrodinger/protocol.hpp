#pragma once

#include "schrodinger/types.hpp"

#include <sstream>
#include <string>

namespace schrodinger::protocol {

// Minimal JSON string escaper so the starter compiles with zero third-party deps.
// Contestants are free to replace this with nlohmann/json in CMakeLists.txt.
inline std::string escape_json(const std::string& input) {
  std::ostringstream oss;
  for (unsigned char c : input) {
    switch (c) {
      case '"':  oss << "\\\""; break;
      case '\\': oss << "\\\\"; break;
      case '\b': oss << "\\b";  break;
      case '\f': oss << "\\f";  break;
      case '\n': oss << "\\n";  break;
      case '\r': oss << "\\r";  break;
      case '\t': oss << "\\t";  break;
      default:
        if (c < 0x20) {
          static const char kHex[] = "0123456789abcdef";
          oss << "\\u00" << kHex[(c >> 4) & 0xF] << kHex[c & 0xF];
        } else {
          oss << static_cast<char>(c);
        }
    }
  }
  return oss.str();
}

inline std::string serialize_exec_request(const ExecRequest& req) {
  std::ostringstream oss;
  oss << "{"
      << "\"session_id\":\"" << escape_json(req.session_id) << "\","
      << "\"snapshot_path\":\"" << escape_json(req.snapshot_path) << "\","
      << "\"command\":[";
  for (size_t i = 0; i < req.command.size(); ++i) {
    if (i > 0) oss << ",";
    oss << "\"" << escape_json(req.command[i]) << "\"";
  }
  oss << "],"
      << "\"timeout_ms\":" << req.timeout_ms << ","
      << "\"work_root\":\"" << escape_json(req.work_root) << "\""
      << "}";
  return oss.str();
}

inline std::string serialize_exec_result(const ExecResult& res) {
  std::ostringstream oss;
  oss << "{\n"
      << "  \"session_id\": \"" << escape_json(res.session_id) << "\",\n"
      << "  \"status\": \"" << to_string(res.status) << "\",\n"
      << "  \"exit_code\": " << res.exit_code << ",\n"
      << "  \"duration_ms\": " << res.duration_ms << ",\n"
      << "  \"stdout\": \"" << escape_json(res.stdout_text) << "\",\n"
      << "  \"stderr\": \"" << escape_json(res.stderr_text) << "\",\n"
      << "  \"view_path\": \"" << escape_json(res.view_path) << "\",\n"
      << "  \"error_msg\": \"" << escape_json(res.error_msg) << "\"\n"
      << "}";
  return oss.str();
}

} // namespace schrodinger::protocol
