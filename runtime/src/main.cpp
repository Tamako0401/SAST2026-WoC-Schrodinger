#include "launcher.hpp"
#include "schrodinger/protocol.hpp"

#include <iostream>
#include <string>

namespace {

void print_usage() {
  std::cout
      << "schrodinger-runtime (Linux Executor Starter)\n"
      << "Usage:\n"
      << "  schrodinger-runtime --version\n"
      << "  schrodinger-runtime --ping\n"
      << "  schrodinger-runtime exec --request <path-or-stdin>\n"
      << "  schrodinger-runtime cleanup --session <session_id>\n";
}

} // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    print_usage();
    return 1;
  }

  std::string cmd = argv[1];
  if (cmd == "--help" || cmd == "-h") {
    print_usage();
    return 0;
  }
  if (cmd == "--version") {
    std::cout << "schrodinger-runtime 0.1.0\n";
    return 0;
  }
  if (cmd == "--ping") {
    std::cout << "{\"ok\":true,\"component\":\"schrodinger-runtime\",\"version\":\"0.1.0\"}\n";
    return 0;
  }

  if (cmd == "exec") {
    // TODO(Linux Group - Stage 1 & 2):
    // 1. Parse ExecRequest JSON from --request <file> or stdin.
    // 2. Stage 1: Prepare isolated working copy, spawn command in its own process group,
    //    capture stdout/stderr/exit_code/duration_ms, and kill the whole process group on timeout.
    // 3. Stage 2: Mount OverlayFS with lowerdir=snapshot_path, fresh upperdir/workdir,
    //    run inside merged view (optionally wrapped with Bubblewrap / namespaces),
    //    and leave merged view mounted so the C++ engine can diff/materialize before cleanup.
    schrodinger::ExecResult res;
    res.session_id = "stub";
    res.status = schrodinger::ExecStatus::kLaunchError;
    res.error_msg = "TODO(Linux): implement `schrodinger-runtime exec` (see runtime/src/main.cpp)";
    std::cout << schrodinger::protocol::serialize_exec_result(res) << "\n";
    return 2;
  }

  if (cmd == "cleanup") {
    // TODO(Linux Group - Stage 2):
    // Unmount the session's OverlayFS merged view and reclaim temporary upper/work directories.
    std::cerr << "TODO(Linux): implement `schrodinger-runtime cleanup`\n";
    return 2;
  }

  std::cerr << "Unknown command: " << cmd << "\n";
  print_usage();
  return 1;
}
