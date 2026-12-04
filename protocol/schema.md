# Engine ↔ Runtime JSON 通信协议

引擎通过两个 CLI 操作交接一次执行。真实执行器的命令名为 `schrodinger-runtime`。联调时可替换为 `python3 protocol/mock_runner.py`。在仓库根目录运行下列命令即可观察完整生命周期。

```bash
python3 protocol/mock_runner.py exec --request protocol/examples/exec_request.json
# 从 JSON 的 view_path 读取构建结果，或将其复制为新快照。
python3 protocol/mock_runner.py cleanup --session sess-demo-001
```

## 执行请求

`exec --request <file>` 从 UTF-8 JSON 文件读取一个对象，`exec --request -` 从标准输入读取。相对路径以执行器进程的当前工作目录为基准，示例中的 `./fixtures/sample_project` 以仓库根目录为基准。

| 字段 | 类型 | 约定 |
| --- | --- | --- |
| `session_id` | string | 引擎应提供唯一 ID。首字符为 ASCII 字母或数字，其余可用 ASCII 字母、数字、点、下划线和短横线，总长 1–64 个字符。Mock 对省略该字段的请求生成 ID 并在结果中返回。 |
| `snapshot_path` | string | 已存在的快照目录。真实执行器从第 2 关起将其作为 OverlayFS 的 lowerdir。 |
| `command` | string[] | 完整 argv。数组和可执行文件名均须非空。允许空字符串参数，路径与参数均不能含 NUL。执行器直接传递 argv，脚本可显式使用 `["bash", "build.sh"]`。 |
| `timeout_ms` | integer | 允许 1–2147483647 毫秒，默认为 10000。超时终止整个进程组。 |
| `work_root` | string | 可选或留空，使用执行器的本地临时目录。Mock 支持当前用户拥有且其他用户不可写的目录，或系统/当前用户拥有的 sticky 临时目录。会话目录须位于快照树之外。 |

## 执行结果

`exec` 在标准输出写出一个 JSON 对象。命令的标准输出和错误输出分别放在结果字段中。成功交付协议结果时 CLI 退出码为 0，包括收到非法 JSON 或执行失败后交付的 `launch_error`。调用方先检查 CLI 退出码，再解析 JSON，通过 `status` 判断任务结果。Starter 的真实执行器入口尚待选手实现。

| 字段 | 类型 | 约定 |
| --- | --- | --- |
| `session_id` | string | 会话 ID。Mock 在无有效 ID 且请求无法解析时返回空串。 |
| `status` | string | `ok`、`nonzero_exit`、`timeout`、`launch_error` 之一。 |
| `exit_code` | integer | `ok` 为 0，`nonzero_exit` 为实际退出码（Mock 对信号终止返回负信号编号），`timeout` 与 `launch_error` 为 -1。 |
| `duration_ms` | integer | 非负毫秒数。Mock 计入视图准备和命令运行，启动失败时可为 0。 |
| `stdout`、`stderr` | string | 捕获的文本。Mock 将非 UTF-8 字节替换为 U+FFFD。 |
| `view_path` | string | 可读的绝对路径，格式由执行器决定。前三种状态保留视图。`launch_error` 返回空串，调用方无需清理该请求。 |
| `error_msg` | string | 启动失败或超时的诊断信息，正常和非零退出时为空。 |

可对照 [请求](examples/exec_request.json)、[正常结果](examples/exec_response_ok.json)、[非零退出](examples/exec_response_nonzero.json)、[超时](examples/exec_response_timeout.json) 和 [启动失败](examples/exec_response_launch_error.json)。示例中的耗时和绝对路径仅作展示。

## 视图读取和回收

1. 执行器运行命令，待进程结束后保留 `view_path`。不同会话分别拥有自己的视图。重复使用尚未清理的 ID 会得到 `launch_error`，原有视图仍归原请求所有。
2. 引擎使用返回的路径读取差异或固化快照。即使命令以非零码退出或超时，也可读取执行期间留下的变更。
3. 引擎读取完毕后调用 `cleanup --session <session_id>`。真实执行器应先卸载视图，再回收该会话的临时目录。Mock 按 ID 在当前用户的私有索引中定位自定义 `work_root` 下的视图。两次 CLI 调用须使用同一 Linux 用户和同一临时目录环境（包括 `TMPDIR`），允许更换工作目录。
4. 清理成功返回 `{"ok":true,"session_id":"sess-demo-001","removed":true}`。合法 ID 已无资源时仍成功，`removed` 为 `false`。正在执行的会话、非法 ID 或清理失败返回非零退出码和 `{"ok":false,"error":"诊断信息"}`。Mock 的旧参数 `--view` 仅用于已登记的精确视图路径。

## Mock 的执行环境

Mock 在 Linux 上复制快照，保留符号链接，并以当前用户身份运行命令。文件系统、网络和用户权限与宿主相同，命令可以访问视图以外的文件。请使用可信脚本、快照、路径和本地临时目录。实验中需要验证 Namespace、OverlayFS 和隔离策略时，使用 Linux 虚拟机与自己实现的执行器。
