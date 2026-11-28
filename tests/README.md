# 逐关公开测试说明

- `check_env.sh`：Linux 虚拟机环境自检（编译器、CMake、Python 3、OverlayFS 内核支持）。
- `smoke_test.py`：Starter Repo 自带的冒烟测试（已接入 CTest），验证编译产物与 `protocol/mock_runner.py` 联调通路。
- 正式逐关公开测试脚手架说明：
  - **第 1 关**：使用 `fixtures/stage1/{ok.sh,exit7.sh,timeout_bg.sh}` 验证正常退出、非零退出码 `7` 及后台子进程超时清理。
  - **第 2 关**：先运行 `labs/overlayfs/check_lab.sh`，再以 `fixtures/sample_project/build.sh` 验证 `diff`、选择性 `commit --path build/output`、提交前冲突预检与 `rollback`。
  - **第 3 关**：使用 `fixtures/stage3/{solution_a.sh,solution_b.sh}` 验证 `fork`、`exec`、多级派生及工具重启后的状态持久化。
  - **第 4 关**：使用 `fixtures/sample_project` 与 `fixtures/stage4/test.sh` 验证五类三方合并规则及合并后行为验证。
  - **第 5 关**：使用 `fixtures/stage5/candidates_metrics.json` 验证固定指标下的门槛过滤、多级升序排序与无推荐边界。
