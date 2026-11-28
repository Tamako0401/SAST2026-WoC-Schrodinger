#pragma once

#include "schrodinger/types.hpp"

#include <string>
#include <vector>

namespace schrodinger::engine {

// Core state engine boundary owned by the C++ team:
//   - Stage 1: Session orchestration & CLI/TUI reporting.
//   - Stage 2: Content-based diff (text & binary), pre-commit conflict check, selective commit & rollback.
//   - Stage 3: Persistent snapshot DAG, named worlds (fork / exec / compare).
//   - Stage 4: Lowest Common Ancestor (LCA) & file-level 3-way merge with conflict detection.
//   - Stage 5: Candidate filtering & multi-key ranking policy.
class WorldEngine {
 public:
  virtual ~WorldEngine() = default;

  virtual int cmd_init(const std::string& workspace_dir) = 0;
  virtual int cmd_run(const std::string& workspace_dir,
                      const std::vector<std::string>& command,
                      int64_t timeout_ms) = 0;
  virtual int cmd_diff(const std::string& session_id) = 0;
  virtual int cmd_commit(const std::string& session_id,
                         const std::vector<std::string>& rel_paths) = 0;
  virtual int cmd_rollback(const std::string& session_id) = 0;
  virtual int cmd_fork(const std::string& base_world, const std::string& new_name) = 0;
  virtual int cmd_exec(const std::string& world_name,
                       const std::vector<std::string>& command,
                       int64_t timeout_ms) = 0;
  virtual int cmd_compare(const std::string& world_a, const std::string& world_b) = 0;
  virtual int cmd_merge(const std::string& world_a,
                        const std::string& world_b,
                        const std::string& target_world) = 0;
};

} // namespace schrodinger::engine
