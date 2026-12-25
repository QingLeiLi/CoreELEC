# E900V21C 历史记录索引

[当前状态与证据](VD1-VPP-CONVERGENCE.md)和[待办](TODO.md)作为执行入口。2026-12-25 整理前的逐轮日志、原始链接、结论变更和已移除的早期实验文档保存在 Git 提交 `a0e1f7459d88b49fb66bc201a0a4a4b7d8e30283`。

```sh
git show a0e1f7459d:e900-port/boards/VD1-VPP-CONVERGENCE.md
git show a0e1f7459d:e900-port/boards/VD1-VPP-CONVERGENCE-HISTORY.md
git show a0e1f7459d:e900-port/boards/TODO.md
git ls-tree -r --name-only a0e1f7459d e900-port/boards
```

查单份旧文件可用 `git show a0e1f7459d:<仓库内路径>`。旧 Actions 固件和大体积实机证据已清理，当前保留范围见 [产物保留说明](LOCAL-ARTIFACTS.md)。CI 用到的抓包、回环图像、寄存器快照和样例仍随当前树保留。

## 复现边界

- **可离线重跑。** 保留了夹具和执行脚本的检查仍可运行。例如 `python3 e900-port/tests/check-playback-session.py` 可重跑播放会话、Stop/replay 和样本窗口判定。
- **可重做实验。** 有源码提交、启动参数、测试片和观察顺序的试验，可以重建基线并复测。例如 [DI 多场对照](DI-FACTORY-WHITEBOX-20261213.md) 保留直织、多场、输出模式和观察顺序；电视表现需要实机验证。
- **只能追溯。** 缺原临时二进制或完整改动记录的轮次不能复原旧运行。USB 二分探针部分轮次只剩槽位和探针参数；build293 虽保留准备和部署脚本，但旧本地镜像已删除，脚本需先恢复输入；有会话截图和寄存器记录时，可复核历史判断。
