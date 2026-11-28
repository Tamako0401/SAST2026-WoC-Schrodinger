# Project Schrödinger｜薛定谔的沙箱（2026 WoC Starter Repo）

> 一个程序可以在自己的世界里任意修改文件、运行命令、制造故障。但在你决定接受这些改变之前，真实世界始终保持原样。

2026 WoC（NJUPT SAST）Linux × C++ 联合开发题 **可分叉事务式沙箱** 的官方 Starter Repo。

## 目录结构

| 目录 / 文件 | 包含内容 | 用途 |
| --- | --- | --- |
| `runtime/` | Linux 执行器骨架（`schrodinger-runtime`），独立入口 | Linux 组开发 Namespace / OverlayFS / 进程管理与清理 |
| `engine/` | C++ 引擎骨架（`schrodinger`），独立入口 | C++ 组开发文件树快照、变更检测、分支 DAG、三方合并、排序与 CLI / TUI |
| `include/` | 公共头文件（`schrodinger/types.hpp`、`protocol.hpp`） | 两组共享数据结构与基础 JSON 协议定义 |
| `protocol/` | `schema.md`、JSON 示例与 `mock_runner.py` 假运行器 | C++ 组可先对接假运行器独立开发；Linux 组可直接发请求单测执行器 |
| `labs/overlayfs/` | 第 2 关跟做实验文档、样例文件、自检脚本与观察记录模板 | 先在虚拟机里理解 OverlayFS 机制，再接入沙箱 |
| `fixtures/` | 样例项目 `sample_project/` 与各关测试脚本、固定指标数据 | 本地开发与逐关验证使用 |
| `tests/` | 环境自检脚本 `check_env.sh` 与 CTest 冒烟测试 `smoke_test.py` | 确认环境、编译与基础协议通路正常 |
| `CMakeLists.txt` | 顶层构建配置 | 同时构建 `schrodinger` 与 `schrodinger-runtime` 并注册测试 |

## 两组分工

- **Linux 组（`runtime/`）**：Namespace 隔离、OverlayFS 文件系统挂载、进程生命周期管理、超时终止进程组与资源回收、运行环境与安全策略。
- **C++ 组（`engine/`）**：文件树与快照管理、内容级变更检测（文本与二进制）、分支与版本关系持久化、基于最近共同祖先的三方合并与冲突检测、候选筛选排序与 CLI / TUI。
- **联调约定**：详见 [`protocol/schema.md`](protocol/schema.md)。命令退出后，挂载视图保持可读，**先由 C++ 引擎完成读取或快照固化，再通知 Linux 执行器卸载与回收**。

## 快速开始（Linux 虚拟机内）

### 1. 环境自检

```bash
bash tests/check_env.sh
```

### 2. 编译构建

```bash
cmake -S . -B build
cmake --build build -j
```

构建完成后会生成两个独立可执行文件：
- `build/engine/schrodinger`（C++ 引擎入口）
- `build/runtime/schrodinger-runtime`（Linux 执行器入口）

### 3. 运行冒烟测试与样例命令

```bash
ctest --test-dir build --output-on-failure
```

也可以手动通过假运行器体验一次隔离执行（原 `fixtures/sample_project/` 不会被改动）：

```bash
./build/engine/schrodinger protocol-sample | python3 protocol/mock_runner.py exec --request -
```

### 4. 第 2 关 OverlayFS 跟做实验

按 [`labs/overlayfs/README.md`](labs/overlayfs/README.md) 手动完成三步实验，运行 `bash labs/overlayfs/check_lab.sh` 自检，并填写 `labs/overlayfs/observation_template.md` 随代码提交。

## 工具与第三方库边界

- 允许使用 **Bubblewrap（`bwrap`）**、成熟的 **JSON 库**（如 `nlohmann/json`）和 **哈希库**（如 OpenSSL / xxHash / SHA-256）。
- 执行编排、变更识别、版本树管理、三方合并与排序选择逻辑需由选手自行实现。
