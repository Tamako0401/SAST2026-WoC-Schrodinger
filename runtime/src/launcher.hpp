#pragma once

#include "schrodinger/types.hpp"

#include <string>

namespace schrodinger::runtime {

// Linux runtime executor boundary (runtime/ module):
//   - Stage 1: 在隔离的会话工作区中进行采样处理,获取 stdout/stderr/exit_code/duration,
//              并终止整个进程组的超时流程。
//   - Stage 2: 安装OverlayFS(下置可调快照,上/上=上=句号可写图层)
//              conmlued=进程工作视图),并保持视图可读性,直到调用 cleanup()。
class Launcher {
 public:
  virtual ~Launcher() = default;

  virtual ExecResult execute(const ExecRequest& request) = 0;
  virtual bool cleanup(const std::string& session_id) = 0;
};

} // namespace schrodinger::runtime
