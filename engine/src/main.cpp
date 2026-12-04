#include "world_store.hpp"
#include "schrodinger/protocol.hpp"

#include <iostream>
#include <string>
#include <vector>

namespace {

void print_usage() {
  std::cout
      << "Project Schrödinger (C++ Engine Starter)\n"
      << "Usage:\n"
      << "  schrodinger --version\n"
      << "  schrodinger protocol-sample\n"
      << "  schrodinger init <workspace>\n"
      << "  schrodinger run --workspace <dir> [--timeout <ms>] -- <cmd...>\n"
      << "  schrodinger diff <session_id>\n"
      << "  schrodinger commit <session_id> --path <rel_path> [--path ...]\n"
      << "  schrodinger rollback <session_id>\n"
      << "  schrodinger fork <base_world> --name <new_world>\n"
      << "  schrodinger exec <world> [--timeout <ms>] -- <cmd...>\n"
      << "  schrodinger compare <world_a> <world_b>\n"
      << "  schrodinger merge <world_a> <world_b> --into <target_world>\n"
      << "  schrodinger select --metrics <json> --min-pass <n> --mode <minimal|fastest>\n"
      << "  schrodinger select --world <name> [--world <name> ...] --tests <json>\n"
      << "                     --min-pass <n> --mode <minimal|fastest>\n";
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
    std::cout << "schrodinger 0.1.0\n";
    return 0;
  }

  if (cmd == "protocol-sample") {
    // Starter helper: emits a sample ExecRequest JSON to verify protocol serialization.
    schrodinger::ExecRequest req;
    req.session_id = "sess-demo-001";
    req.snapshot_path = "./fixtures/sample_project";
    req.command = {"bash", "build.sh"};
    req.timeout_ms = 5000;
    std::cout << schrodinger::protocol::serialize_exec_request(req) << "\n";
    return 0;
  }

  if (cmd == "init" || cmd == "run" || cmd == "diff" || cmd == "commit" ||
      cmd == "rollback" || cmd == "fork" || cmd == "exec" || cmd == "compare" ||
      cmd == "merge" || cmd == "select") {
    // TODO(engine): implement subcommand handlers (see engine/src/world_store.hpp).
    std::cerr << "TODO(engine): subcommand `" << cmd
              << "` is not implemented yet. Start from engine/src/main.cpp.\n";
    return 2;
  }

  std::cerr << "Unknown command: " << cmd << "\n";
  print_usage();
  return 1;
}
