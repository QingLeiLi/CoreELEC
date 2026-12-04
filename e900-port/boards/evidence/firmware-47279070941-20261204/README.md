# 47279070941 已部署到 eMMC 并软启动

2026-12-04，用户明确要求“盒子上线了，部署最新构建吧”。[成功构建](https://github.com/QingLeiLi/CoreELEC/actions/runs/47279070941)，port源码 `6d778b770a6be658b9300ca2c48d1243ded5b096`，artifact `15819271874`，版本 `20261204061256`，decoder/image。不是仅下载或暂存。

## 已执行

- 从本次云端 USB image 提取配套 Image/uInitrd/DTB/SYSTEM，对应云端 fat_readback；离线生成内部 mpt-rw DTB，仍为原厂 V3/8-bit DDR/50MHz，与上一内部 DTB 相同。没有新增切换 MPT 的操作，沿用既有 `e900_emmc_mpt=rw` 启动参数。
- 旧 boot `67542f36-b413-4e52-8dfd-0bce86dd78f5`。备份到 `/storage/e900-validation-47279070941/backup`，更新既有 `/dev/boot` 内核槽及 `/flash` 四文件，原回退组 `.e900-prev472790-*` 保留。更旧 inactive FAT 组在确认已有一致 storage 副本后回收空间。
- 新组放得进原槽位和读取长度，ENV 完全不写，读回摘要仍 `16720aa9…`。BL、MPT、用户数据和 USB 救援优先级不变；未更新实验关机 WOL BL。脚本有异常回退，但不是断电原子更新。
- 显式执行一次 `systemctl reboot`，新 boot `59132d27-d7a5-4db4-8173-e9c9e5588d4b`，已读取新版本。不是冷启动或 PM 验收。

## 新启动结果

- Kodi、ConnMan、Bluetooth、e900-wol active，failed units=0。Kodi TCP JSON-RPC pong，当前窗口 Home；没有发起播放。
- eth0 `.11`、wlan0 `.102` 均有地址；本次以 `.11` SSH 实际通信，不将有地址等同于两接口均已做业务测试。
- eMMC 日志 controller3/chip2a、DDR、8-bit、49.8MHz，当前 dmesg 无检测到的 MMC/EXT4/I/O 错误；未新增压力测试。/flash 115.2MiB、/storage 2.6GiB 可用。
- 源码蓝牙 MTU policy 生成 `E900_BT_ATT_MTU23=1`，Bluetooth ExecStartPre 成功并加载 EnvironmentFile；型号限定返回键规则在 SYSTEM 内。未用旧临时二进制修补，新构建的真实遥控器输入/重连仍待验。
- `/sys/module/hdmitx20/parameters/gxlx2_suspend_phy_preoff=Y`，`gxlx2_suspend_phy_first=N`：旧电视候选默认值已从新镜像加载，不代表本次已复验旧电视 PM。
- `/sys/module/dwmac_meson/parameters/e900_poweroff_wol=N`：0064 已 ARM 构建并部署，保持默认关闭。配套实验 BL 仍未部署，不能声称关机 WOL 已可用。
- HDMI HPD0/ready0。启动时等 disp_cap 超时后 Kodi 正常进入 Home；没有 HDMI 时不作电视画面、视频或显示恢复结论。本次未再关机、休眠或改显示寄存器。

## 证据与回退

[配套来源](provenance.json)、[部署过程](deployment.jsonl)、[内部DT转换](internal.dtb.json)、[最终新启动](postboot.json)、[新启动内核](postboot.dmesg.gz)。执行脚本 `update-internal.py` 限定这一次旧boot/run；默认只读预检，`--apply` 才更新。不要不审查就复用到下一boot或其他机器。

回退备份含旧 `boot.bin`、`env.bin` 及四文件。需回退时恢复配套 raw boot 与 FAT 文件，不能仅恢复 SYSTEM。ENV 本轮未写，不需要为了回退额外重写。回退仍须按当时的运行介质、空间及恢复条件执行。

私有下载在项目旁 `cloud-artifacts/47279070941`；原始研究 BL 独立保留，没有加入本次 payload。
