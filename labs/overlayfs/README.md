# OverlayFS 跟做实验（第 2 关前置）

本实验帮助你直接观察 Linux OverlayFS 的四个核心目录（`lower` / `upper` / `work` / `merged`）以及 **copy-up** 和 **whiteout** 机制。

## 实验步骤

在比赛虚拟机中打开 Bash，让 `$HOME` 指向虚拟机自己的 Linux 文件系统。上层和工作目录需要位于同一文件系统。下面的命令从仓库根目录开始，三个步骤在同一个终端完成。

### ① 创建目录并挂载

```bash
lab=$(mktemp -d "$(cd -- "$HOME" && pwd -P)/overlay-lab.XXXXXX")
echo "$lab"
mkdir "$lab"/{lower,upper,work,merged}
printf 'old\n' > "$lab/lower/edit.txt"
printf 'keep me\n' > "$lab/lower/delete.txt"
sudo mount -t overlay overlay \
  -o "lowerdir=$lab/lower,upperdir=$lab/upper,workdir=$lab/work" \
  "$lab/merged"
cat "$lab/merged/edit.txt" "$lab/merged/delete.txt"
ls -la "$lab/upper"
```

### ② 修改、新增与删除

```bash
printf 'new\n' > "$lab/merged/edit.txt"
printf 'artifact\n' > "$lab/merged/created.txt"
rm "$lab/merged/delete.txt"
ls -la "$lab"/{merged,lower,upper}
cat "$lab/lower/edit.txt" "$lab/merged/edit.txt"
cat "$lab/lower/delete.txt"
test ! -e "$lab/merged/delete.txt" && echo 'deleted from merged view'
```

### ③ 卸载并切换新写层重挂

```bash
sudo umount "$lab/merged"
mkdir "$lab"/{upper-b,work-b,merged-b}
sudo mount -t overlay overlay \
  -o "lowerdir=$lab/lower,upperdir=$lab/upper-b,workdir=$lab/work-b" \
  "$lab/merged-b"
cat "$lab/merged-b/edit.txt" "$lab/merged-b/delete.txt"
test ! -e "$lab/merged-b/created.txt" && echo 'new view starts clean'
sudo umount "$lab/merged-b"
python3 labs/overlayfs/cleanup_lab.py "$lab"
```

## 自检脚本与观察记录

- 在仓库根目录运行 `bash labs/overlayfs/check_lab.sh` 会创建独立实验目录，使用 `sudo` 挂载两次，检查文件内容和删除效果，然后卸载并清理。结果对应实际执行脚本的机器。
- 脚本报告卸载失败或挂载状态不明时会输出保留的目录路径。先退出正在使用该视图的终端或进程，检查 `findmnt` 的输出，再从仓库根目录以创建实验的同一用户执行 `python3 labs/overlayfs/cleanup_lab.py "$lab"`。自动实验输出的绝对路径可直接替换 `"$lab"`。
- 在没有挂载权限的 Linux 环境中，`python3 -B labs/overlayfs/test_cleanup.py` 可模拟卸载失败、工作目录权限不足和挂载表读取失败，验证脚本能保留数据并报告失败。
- 请填写同目录下的 `observation_template.md`，作为第 2 关「OverlayFS 实验观察记录」一并提交。
