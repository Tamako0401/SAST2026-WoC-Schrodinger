#pragma once

#include "schrodinger/types.hpp"

#include <string>

namespace schrodinger::runtime {

// Linux runtime boundary owned by the Linux team:
//   - Stage 1: Spawn process in isolated session workspace, capture stdout/stderr/exit_code/duration,
//              and terminate the entire process group on timeout.
//   - Stage 2: Mount OverlayFS (lower=immutable snapshot, upper/work=per-session writable layer,
//              merged=process working view) and keep view readable until cleanup() is invoked.
class Launcher {
 public:
  virtual ~Launcher() = default;

  virtual ExecResult execute(const ExecRequest& request) = 0;
  virtual bool cleanup(const std::string& session_id) = 0;
};

} // namespace schrodinger::runtime
