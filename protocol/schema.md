# Engine ↔ Runtime JSON 通信协议

C++ 引擎（`engine/`）与 Linux 执行器（`runtime/`）通过标准输入输出或临时 JSON 文件交换请求与结果。
开发阶段，C++ 组可先对接本目录下的 `mock_runner.py`，待 Linux 组完成 `schrodinger-runtime` 后无缝切换。

## 1. 执行请求（`ExecRequest`）

由 C++ 引擎发起，传给 `schrodinger-runtime exec --request <file|->`：

```json
{
  "session_id": "sess-001",
  "snapshot_path": "/abs/path/to/snapshots/world0",
  "command": ["bash", "build.sh"],
  "timeout_ms": 5000,
  "work_root": "/tmp/schrodinger-sessions"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `session_id` | string | 本次执行会话的唯一标识 |
| `snapshot_path` | string | 不可变快照目录路径（第 2 关起作为 OverlayFS 的 `lowerdir`） |
| `command` | string[] | 待执行命令及参数（`argv` 形式，直接传入，不经多余 shell 拼接） |
| `timeout_ms` | integer | 超时毫秒数；超时后必须终止整个子进程组 |
| `work_root` | string | 可选，会话临时目录根路径（留空时由执行器在本地 Linux 文件系统创建） |

## 2. 执行结果（`ExecResult`）

由 Linux 执行器输出到 `stdout`：

```json
{
  "session_id": "sess-001",
  "status": "ok",
  "exit_code": 0,
  "duration_ms": 42,
  "stdout": "build done\n",
  "stderr": "",
  "view_path": "/tmp/schrodinger-sessions/sess-001/merged",
  "error_msg": ""
}
```

| 字段 | 取值 / 说明 |
| --- | --- |
| `status` | `"ok"` \| `"nonzero_exit"` \| `"timeout"` \| `"launch_error"` |
| `exit_code` | 进程退出码；超时或启动失败时可为 `-1` |
| `duration_ms` | 实际执行耗时（毫秒） |
| `view_path` | 本次执行结束后的工作区合成视图路径，供 C++ 引擎做 `diff` 或固化只读快照 |
| `error_msg` | 启动或挂载失败时的诊断信息 |

## 3. 视图交接生命周期（联调约定）

1. **执行阶段**：Linux 执行器准备隔离视图并运行命令，进程退出后**保持 `view_path` 可读，不立即卸载**。
2. **读取阶段**：C++ 引擎读取 `ExecResult`，对比 `snapshot_path` 与 `view_path` 生成变更清单，或将 `view_path` 物化为新快照。
3. **回收阶段**：C++ 引擎完成后，显式通知执行器调用 `cleanup --session <session_id>` 卸载 OverlayFS 并回收 `upper`/`work`/`merged` 临时目录。
