#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace schrodinger {

// Execution status returned by Linux runtime executor to C++ engine.
enum class ExecStatus {
  kOk,          // Process exited with code 0
  kNonZeroExit, // Process exited with non-zero exit code
  kTimeout,     // Process exceeded timeout_ms and was terminated with its process group
  kLaunchError  // Failed to prepare isolation/mount or spawn process
};

inline std::string to_string(ExecStatus status) {
  switch (status) {
    case ExecStatus::kOk:
      return "ok";
    case ExecStatus::kNonZeroExit:
      return "nonzero_exit";
    case ExecStatus::kTimeout:
      return "timeout";
    case ExecStatus::kLaunchError:
      return "launch_error";
  }
  return "launch_error";
}

// Request sent from C++ engine -> Linux runtime executor (JSON protocol).
struct ExecRequest {
  std::string session_id;
  std::string snapshot_path;         // Immutable lower snapshot directory
  std::vector<std::string> command;  // argv[0..N] to execute inside merged view
  int64_t timeout_ms = 10000;        // Hard timeout in milliseconds
  std::string work_root;             // Optional state directory for upper/work/merged
};

// Response returned from Linux runtime executor -> C++ engine (JSON protocol).
// Lifecycle contract:
//   The mounted view (`view_path`) MUST remain readable after process exit
//   until the C++ engine finishes reading/persisting it and invokes cleanup.
struct ExecResult {
  std::string session_id;
  ExecStatus status = ExecStatus::kLaunchError;
  int exit_code = -1;
  int64_t duration_ms = 0;
  std::string stdout_text;
  std::string stderr_text;
  std::string view_path;   // Path to merged/isolated workspace view for diff/snapshot
  std::string error_msg;   // Optional diagnostic when status == kLaunchError
};

// Stage 2: File tree diff entry.
enum class ChangeKind {
  kAdded,
  kModified,
  kDeleted
};

struct ChangeEntry {
  std::string rel_path; // Relative path inside workspace (must never escape root)
  ChangeKind kind = ChangeKind::kModified;
  bool is_dir = false;
};

// Stage 3: Persistent snapshot node in version DAG.
struct WorldSnapshot {
  std::string snapshot_id;
  std::vector<std::string> parent_ids; // Empty for world0, 1 for fork/exec, 2 for merge
  std::string storage_path;
};

// Stage 4: Three-way merge conflict record.
enum class ConflictKind {
  kModifyModify,
  kDeleteModify,
  kParentChild,
  kAmbiguousLca
};

struct MergeConflict {
  std::string rel_path;
  ConflictKind kind = ConflictKind::kModifyModify;
  std::string reason;
};

// Stage 5: Candidate evaluation & ranking policy.
struct CandidateMetrics {
  std::string world_name;
  int passed_tests = 0;
  int total_tests = 0;
  int changed_files = 0;
  int64_t duration_ms = 0;
};

enum class RankMode {
  kMinimalChanges, // changed_files ASC -> duration_ms ASC -> world_name ASC
  kFastest         // duration_ms ASC -> changed_files ASC -> world_name ASC
};

struct RankPolicy {
  int min_passed_tests = 0;
  RankMode mode = RankMode::kMinimalChanges;
};

} // namespace schrodinger
