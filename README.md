# Project Schrödinger｜薛定谔的沙箱（2026 WoC Starter Repo）

> 一个程序可以在自己的世界里任意修改文件、运行命令、制造故障。但在你决定接受这些改变之前，真实世界始终保持原样。

2026 WoC（NJUPT SAST）由 **Linux 组 × C++ 组联合出题**的综合开发题 **可分叉事务式沙箱** 的 Starter Repo。每位选手需独立完成整套沙箱，综合运用两个方向的系统与工程知识。

## 从自己的 Fork 开始

1. 在 GitHub 页面右上角点 **Fork**，将仓库建在自己的账号下。打开自己的 Fork，在 **Code** 中复制 HTTPS 地址，在 Linux 虚拟机里执行 `git clone 你的仓库地址`，然后进入仓库目录。用 `git remote -v` 确认 `origin` 指向自己的账号。
2. 打开自己 Fork 的 **Actions** 页。如果 GitHub 提示启用工作流，点击启用。此后推送到自己仓库的任意分支，或向自己仓库创建 PR，都会触发 **WoC starter checks**。
3. 用下面的命令编译并跑基础检查，再从第 1 关开始实现。提交作业时提供自己的 Fork 链接、评测用的提交 SHA（`git rev-parse HEAD`）和题面要求的实验记录、演示。日常提交直接推到自己的 Fork 即可。

比赛使用主办方分发的 Linux 虚拟机。镜像下载地址、版本和导入方式请以比赛通知为准；本仓库提供虚拟机启动后的工具链和挂载自检。将项目放在虚拟机原生 Linux 文件系统（如家目录）内。完整功能与评分见[飞书题面](https://njupt-sast.feishu.cn/wiki/Ovy7wSInEix4OMkUUldcZN4Ynhd)。

## 目录结构

| 目录 / 文件 | 包含内容 | 用途 |
| --- | --- | --- |
| `runtime/` | 执行器骨架（`schrodinger-runtime`），独立入口 | 实现 Namespace / OverlayFS / 进程管理与清理（Linux 侧核心模块） |
| `engine/` | 引擎骨架（`schrodinger`），独立入口 | 实现文件树快照、变更检测、分支 DAG、三方合并、排序与 CLI / TUI（C++ 侧核心模块） |
| `include/` | 公共头文件（`schrodinger/types.hpp`、`protocol.hpp`） | 执行器与引擎共享的数据结构及基础 JSON 协议定义 |
| `protocol/` | `schema.md`、JSON 示例与 `mock_runner.py` 假运行器 | 开发引擎逻辑时可先对接假运行器单测；开发执行器时可直接构造 JSON 请求单测 |
| `labs/overlayfs/` | 第 2 关跟做实验文档、样例文件、自检脚本与观察记录模板 | 先在虚拟机里理解 OverlayFS 机制，再接入沙箱 |
| `fixtures/` | 样例项目 `sample_project/` 与各关测试脚本、固定指标数据 | 本地开发与逐关验证使用 |
| `tests/` | 环境自检、骨架测试、五关公开验收与命令约定 | 初次克隆时检查骨架，开发时按关验证实现 |
| `CMakeLists.txt` | 顶层构建配置 | 同时构建 `schrodinger` 与 `schrodinger-runtime` 并注册测试 |

## 双模块职责切分

为了方便拆解复杂度与独立单测，整套工具划分为**执行器（`runtime/`）**与**引擎（`engine/`）**两个模块，由你完整实现并通过 JSON 协议串联：

- **执行器模块（`runtime/` · Linux 组考点）**：Namespace 隔离、OverlayFS 文件系统挂载、进程生命周期管理、超时终止进程组与资源回收、运行环境与安全策略。
- **引擎模块（`engine/` · C++ 组考点）**：文件树与快照管理、内容级变更检测（文本与二进制）、分支与版本关系持久化、基于最近共同祖先的三方合并与冲突检测、候选筛选排序与 CLI / TUI。
- **模块联调约定**：详见 [`protocol/schema.md`](protocol/schema.md)。命令退出后，挂载视图保持可读，**先等待引擎完成读取或快照固化，再通知执行器卸载与回收**。

## 快速开始（Linux 虚拟机内）

### 1. 环境自检

```bash
bash tests/check_env.sh
```

默认检查本机工具。加 `--build` 可验证实际编译，加 `--overlay-probe` 可在比赛虚拟机中验证真实挂载。后者会调用需要挂载权限的实验脚本。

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
(cd build && ctest --output-on-failure)
```

也可以通过假运行器在项目副本里运行仓库自带的可信样例，然后清理会话：

```bash
./build/engine/schrodinger protocol-sample | python3 protocol/mock_runner.py exec --request -
python3 protocol/mock_runner.py cleanup --session sess-demo-001
```

骨架初始状态应通过默认测试。`init`、`run`、`diff` 等命令会提示 TODO，对应选手要完成的关卡。

### 4. 第 2 关 OverlayFS 跟做实验

按 [`labs/overlayfs/README.md`](labs/overlayfs/README.md) 手动完成三步实验，运行 `bash labs/overlayfs/check_lab.sh` 自检，并填写 `labs/overlayfs/observation_template.md` 随代码提交。

### 5. 启用已完成关卡的验收

例如，完成第 1、2 关后，在比赛虚拟机的仓库根目录执行：

```bash
cmake -S . -B build -DWOC_STAGE=2
cmake --build build -j
(cd build && ctest --output-on-failure)
(cd build && ctest -R '^public_stage_2$' --output-on-failure)
```

`WOC_STAGE` 的取值为 0–5，表示累计验收到第几关。它会保存在该构建目录的 CMake 缓存中。设置为 0 可返回基础检查。每关的输入、预期行为和从合并到选择性提交的演示见[公开测试说明](tests/README.md)。

### Fork 的 CI 和合并门禁

- **日常推送**：每个 Fork 默认运行基础检查，并在 GitHub 托管的临时 Ubuntu 虚拟机上跑一次真实 OverlayFS 实验。在自己仓库的 **Settings → Secrets and variables → Actions → Variables** 新建仓库变量 `WOC_STAGE`，例如填 `1`，之后每次 push 和 PR 都会累计验收到该关。工作流也支持在 **Actions → WoC CI → Run workflow** 一次性选择关数。
- **强制合并前通过**：需要这一约束的仓库，在该检查首次运行后，由管理员到 **Settings → Rules → Rulesets** 为默认分支建立启用的分支规则，选择 **Require a pull request before merging** 和 **Require status checks to pass**，添加 `WoC starter checks`。个人独立开发可将必需审查人数设为 0，再从功能分支向自己的默认分支发 PR。每个仓库分别管理这项设置。
- **正式评测**：学生拥有自己 Fork 的代码、CI 配置和变量。评委应检出提交 SHA，用主办方保存的公开测试版本在统一虚拟机执行验收。第 2 关起涉及实际挂载，托管 runner 的权限和文件系统环境可能与比赛虚拟机不同。

### 各阶段的运行边界

第 1 关可用目录副本验证可信样例的执行、输出和进程清理。Mock 在宿主用户权限下运行，只用于协议联调。第 2 关起，选手的真实执行器需在虚拟机中提供 OverlayFS 合成视图，引擎在回收前读取或固化它。正式实现按题面限制写入范围，覆盖普通文件、空目录和二进制内容，并可明确拒绝符号链接、特殊文件。资源配额的具体阈值以赛方公布的评分标准为准。

## 工具与第三方库边界

- 允许使用 **Bubblewrap（`bwrap`）**、成熟的 **JSON 库**（如 `nlohmann/json`）和 **哈希库**（如 OpenSSL / xxHash / SHA-256）。
- 执行编排、变更识别、版本树管理、三方合并与排序选择逻辑需由选手自行实现。
