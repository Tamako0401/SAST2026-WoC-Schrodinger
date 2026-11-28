# OverlayFS 跟做实验（第 2 关前置）

本实验帮助你直接观察 Linux OverlayFS 的四个核心目录（`lower` / `upper` / `work` / `merged`）以及 **copy-up** 和 **whiteout** 机制。

## 实验步骤

在比赛虚拟机的 Linux 本地文件系统中依次执行以下三步（不要在宿主机共享目录或 NTFS 挂载路径上执行）：

### ① 创建目录并挂载

```bash
lab=$(mktemp -d "$HOME/overlay-lab.XXXXXX")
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
```

## 自检脚本与观察记录

- 可直接运行 `./check_lab.sh` 自动验证当前虚拟机是否支持 OverlayFS 以及三步行为是否正常。
- 请填写同目录下的 `observation_template.md`，作为第 2 关「OverlayFS 实验观察记录」一并提交。
