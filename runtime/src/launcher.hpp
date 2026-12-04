#pragma once

#include "schrodinger/types.hpp"

#include <string>

namespace schrodinger::runtime {

// 第 1 关：在隔离工作区执行命令，记录标准输出、标准错误、退出码和耗时。
// 超时时终止整个进程组。
// 第 2 关：用只读快照作为 lowerdir，为会话分配独立的 upperdir 和 workdir。
// 命令从 merged 视图读写；命令退出后仍保留视图，供引擎读取或固化快照。
// 引擎调用 cleanup() 后才卸载视图并回收本次会话的临时资源。
class Launcher {
 public:
  virtual ~Launcher() = default;

  virtual ExecResult execute(const ExecRequest& request) = 0;
  virtual bool cleanup(const std::string& session_id) = 0;
};

} // namespace schrodinger::runtime
