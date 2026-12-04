# 逐关公开验收

在 Linux 虚拟机的仓库根目录运行。每一关使用新的临时工作区，每次 CLI 调用都会启动一个新进程。可以直接选关，所选关会调用它依赖的前序功能。公开验收使用选手自己的两个二进制文件。

```bash
bash tests/check_env.sh
cmake -S . -B build
cmake --build build -j
python3 tests/fixture_tests.py
python3 tests/acceptance.py --stage 1 \
  --engine build/engine/schrodinger --runtime build/runtime/schrodinger-runtime
```

将 `--stage` 改为 2 至 5 即可切换。第 2 关需要能真实挂载内核 OverlayFS 的 Linux 环境，并使用本地 Linux 文件系统存放临时目录。可先按 `labs/overlayfs/README.md` 完成实验。默认 Starter 冒烟测试和夹具自检可以独立运行，未实现的业务子命令在公开验收中应当报错。

| 关 | 命令与可观察结果 |
| --- | --- |
| 1　运行会话 | 分别通过 runtime 协议和 engine 的 `init/run` 执行成功、退出 7、找不到程序和超时四种命令。检查输出通道、退出码和会话 ID，使用唯一进程标记在 Linux 宿主的 `/proc` 验证后台进程已结束。 |
| 2　事务 | 在命令的 cwd 检查 OverlayFS 及设备号，再从交接视图核对结果、lower 和 cleanup。任何提交前先从同一快照创建两个独立会话，验证空目录、等长同时间戳的二进制修改，以及相同内容重写应从 diff 排除。先仅提交 `build/output`，再从同一会话提交空目录。另一个会话中，某个选中路径被外部改写时整批零写回，回滚后无法继续提交。 |
| 3　世界分叉 | 从 world0 派生 A、B 并执行样例脚本。对共同基线，A 修改了 README，B 删除了同一文件，双方分别修改 config。继续派生 A1、A2，新进程可以恢复各分支的独立状态。 |
| 4　三方合并 | 检查双方相同内容、双方删除、单边变化、同路径不同内容、删除与修改、父目录与子路径冲突。构造非根最近共同祖先以及两个互不为祖先的最近共同祖先。以分支内执行实际行为测试区分文件合并成功、语义验证失败及成功验证后的选择性提交。 |
| 5　候选选择 | 从两个实际分支运行同一份测试清单，核对通过数、变更数和耗时，按门槛选择。另用 A–E 固定数据验证两个排序模式和无推荐结果，用额外并列数据检查次关键字和名字排序。 |

## 验收用 CLI 约定

机器输出写 stdout，诊断可写 stderr。以下有结果字段的命令在 stdout 输出一个 JSON 对象，允许添加字段。完成请求的进程退出 0，包括已得到 `nonzero_exit`、`timeout`、`launch_error` 的执行请求。不能完成的管理操作返回非零。无需输出字段的管理命令只检查退出状态。CLI 可以同时提供其他人机界面。

引擎由工作区之外的同一目录调用。测试通过 `SCHRODINGER_RUNTIME` 指定执行器的绝对路径，也将其目录加入 PATH。测试为每个案例单独设置 HOME、XDG 数据和状态目录及 TMPDIR。实现可以在这些位置、当前目录或工作区内的 `.schrodinger/` 保存自身元数据。工作区检查排除顶层 `.schrodinger/`。

| 调用 | 所需结果 |
| --- | --- |
| `runtime exec --request -`、`runtime cleanup --session ID` | 执行请求和返回值见 [协议](../protocol/schema.md)。第 1 关允许使用独立目录副本，第 2 关起要求真实 OverlayFS、可读视图和显式回收。 |
| `init WORKSPACE` | 绑定工作区和初始快照 world0。 |
| `run --workspace WORKSPACE --timeout MS -- CMD ARG...` | 返回 `session_id, status, exit_code, stdout, stderr, error_msg`。每次执行有独立 ID。 |
| `diff ID` | 返回 `{"changes":[{"rel_path":"config.json","kind":"modified","is_dir":false}]}`。路径相对工作区，kind 为 `added/modified/deleted`，顺序任意。新增非空目录的目录条目可额外报告，新增空目录本身必须报告。 |
| `commit ID --path REL [--path REL ...]`、`rollback ID` | 检查所有选中路径的基线后再写回。冲突返回非零。部分提交后，其他改动仍可通过原会话继续提交。回滚丢弃剩余改动，保留已提交路径及其他真实文件。 |
| `fork BASE --name NAME`、`exec NAME -- CMD ARG...` | fork 记录派生关系。exec 返回与 run 相同的会话和执行状态，并保留分支上的结果。 |
| `compare LEFT RIGHT` | 返回 `left_changes`、`right_changes`，分别是两个分支相对于共同祖先的条目列表，结构同 diff。 |
| `merge LEFT RIGHT --into DEST` | 成功时创建目标。冲突时返回非零和 `{"conflicts":[{"rel_path":"README.md","kind":"delete_modify"}]}`，保留源分支，目标不存在。种类还包括 `modify_modify`、`parent_child` 和 `ambiguous_lca`。目录冲突可报父目录或子路径，多 LCA 歧义只检查 kind。 |
| `select --world A --world B --tests MANIFEST --min-pass N --mode MODE` | 在每个候选中实际运行清单的每一组 argv，以退出码 0 计通过。返回 `candidates`（含所有候选）、符合门槛的 `order` 和首选 `recommended`。 |
| `select --metrics JSON --min-pass N --mode MODE` | 输入对象含 `candidates` 数组，直接使用固定指标，返回 `order`、`recommended`。没有符合门槛的候选时返回空数组和 JSON null，退出 0。 |

select 的每个指标对象含 `world, passed_tests, total_tests, changed_files, duration_ms`。在实际候选用例里，`changed_files` 统计候选相对 world0 的变更文件数，`duration_ms` 记录完成该候选测试清单的墙钟时间（毫秒）。夹具含 0.1 秒的等待，测试只设宽松下限。达标后，`minimal` 按变更数、耗时、世界名升序，`fastest` 按耗时、变更数、世界名升序。

## 第 4 关可执行演示

运行下列命令会创建一次全新的临时工程，依次演示拒绝冲突、通过行为测试并提交、以及文件合并后行为测试失败。脚本输出失败的具体命令和诊断。

```bash
python3 tests/acceptance.py --stage 4 \
  --engine build/engine/schrodinger --runtime build/runtime/schrodinger-runtime
```

合并演示使用 `fixtures/sample_project`，在初始化前将 `fixtures/stage4/` 的脚本放入项目根目录，并给 `test.sh` 执行权限。基线配置使用 8080，基线 `healthcheck.sh` 接受 8080、9000。缺少配置或探针时 `test.sh` 会报出缺失文件。端口分支切换到 9000，文档分支增加部署说明，组合后仍通过测试。另一个分支将探针限制为 8080，它在原配置中也能独立通过。它与端口分支修改不同文件，合并后 `./test.sh` 会报告 `SEMANTIC CONFLICT`。

普通 run 以该次运行选定的起点快照作为 diff 和提交预检的基线。对于派生世界的 `exec D`，`diff ID` 比较命令执行前后的 D，而 `commit ID --path …` 比较最终 D 与其对应真实工作区的 world0，并依据 world0 预检选定路径。因而一次只读验证的 diff 可以为空，同一会话仍可将 D 中已验证的 `config.json` 与 `deployment.txt` 提交到真实目录。

第 2 关在被执行命令里读取 cwd 所在文件系统，支持私有挂载命名空间、合成视图子目录及通过其他路径交接视图。对已经使用 overlay 的宿主，检查会排除启动测试前已有的 overlay 设备。若选手程序失败后在临时目录遗留可见挂载，脚本会保留现场并打印路径，以免递归清理已挂载的文件树。
