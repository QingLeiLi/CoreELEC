# E900 关机 WOL 适配候选

2026-12-04。用户要求适配关机唤醒。本轮完成源码、实验 BL 和离线测试；**尚未 ARM 构建、未部署、未关机实测，不是已验证功能。** 本轮未访问盒子。

## 两端改动

1. Linux `0064-e900-poweroff-wol-opt-in.patch`：为 `dwmac-meson` 增加默认关闭的 `e900_poweroff_wol` 参数。仅 SYSTEM_POWER_OFF、本板 DT ID、GXLX2、内置 PHY=1、厂商 WOL 标志开启、匹配内置 PHY ID、接口仍 UP、device wake 开启且当前 wolopts 含 WAKE_MAGIC 时命中。平台有额外 suspend/exit 电源回调时拒绝，不推测其保电行为。命中后复用 `stmmac_pltfr_suspend()` 停止 DMA/队列，跳过原 `internal_phy_remove()` 和模拟电源关闭。记录 quiesce 返回值；非零不声称准备成功。重启/普通 halt/休眠及未命中情况保持原关机代码。
2. `bl301-poweroff-sources.S`：保留厂商整个响应，只增加 Ethernet source bit9。关机 mask 从 `0xd4` 变为 `0x2d4`；休眠仍为 `0x3d4`。继续复用已有 IRQ23 arm/poll/disarm，不改 GPIO/PWM 电源回调、DDR、BL2/BL31/BL33。
3. `prepare-wol-firmware.py --poweroff-wol-experimental` 显式选择此候选；不带参数的有线 BL30/BL301 输出仍与既有 hash 完全相同。暂拒绝与 `--wowlan-experimental` 同时启用，两项未经验证不能混装。manifest 明确标为未实测。

此处的“关机”指 Linux 结束、进入固件等待唤醒；不意味着断电，也没有新增“DDR 电源已断”的承诺。真正开机必须出现新的 Linux boot_id，不能用恢复旧会话替代验收。

## 构建与产物

云端沿现有 decoder / image 构建，即可包含默认关闭的 Linux 参数；没有新增 Actions 选项，不需要为此启用 source_trace 或 VDIN capture。宿主 C 对照已加入昂贵编译之前的 CI。新 Linux 补丁按现有缓存规则重建 linux/media，兼容工具链保留。

私有离线产物（不提交 Git、不自动刷入）：

```
../trial-build297/poweroff-wol-20261204/
../trial-build297/poweroff-wol-20261204-packed/
```

第二目录的 `bootloader.research-not-for-flash.bin` 是研究 FIP，**不是 AML 线刷包**；不得直接作为新用户正式固件分发。只在匹配内核与恢复条件就绪后重新核对当前 BL，按本机已有受控 BL 更新步骤评审部署。本轮没有生成设备写入命令。

重现：使用确切借用组件 `trial-build297/bootloader-offline`，在具有 keystone/capstone/unicorn 的 Python 环境运行：

```sh
python e900-port/scripts/prepare-wol-firmware.py \
  --input ../trial-build297/bootloader-offline \
  --output /tmp/e900-poweroff-new \
  --poweroff-wol-experimental
python e900-port/tests/check-poweroff-wol-firmware.py \
  ../trial-build297/bootloader-offline
```

## 已执行的验证及边界

- 真实 Linux helper/shutdown 与固定上游 baseline 对照，GNU89/99 严格编译；4096 组合、属性读取失败、平台电源回调、非关机状态与 quiesce 错误记录通过。PHY/电源动作是 mock，不代表电气保电。
- 执行实际 Thumb 源回调与厂商 `detect_key`：mode0/1 无事件走到 WFI，模拟后续 IRQ23 slot 事件后返回 ETH reason10；mode0/1 反复 arm/cleanup 清理 slot、还原向量。MMIO/中断到达及 UART helper 是模型；不是关机后真的收到网络包。
- 实际 sender/receiver/task-stack 初始化与候选长度通过，封装/解密/提取回读一致；BL2/BL31/BL33 不变。该 sender 测试**不覆盖 BL31 关机后重新启动分支**。
- 全补丁、installer、缓存测试通过。参考 [测试结果](evidence/poweroff-wol-20261204/host-results.txt)、[候选 manifest](evidence/poweroff-wol-20261204/candidate-manifest.json)、[封装报告](evidence/poweroff-wol-20261204/pack-verification.json)。

## 实机实验顺序与停止条件

1. 先构建并部署配套内核，保持参数 off，检查普通启动/网络与现有休眠 WOL 不退化。核对参数存在，读取实际 PHY ID、平台回调与 `ethtool eth0`。本轮不把历史盒子在线状态当实时状态。
2. 仅在能恢复 BL 且用户在场可断电/线刷时，核对当前 BL 与备份、USB 救援优先、线刷底包/工具，再部署实验 BL。保持 Wi-Fi 关机唤醒另线，不混装实验 WoWLAN。
3. 确认新 Linux 与 BL 成对后，才在本轮运行时设 `e900_poweroff_wol=Y`（实际参数路径以 `/sys/module/*/parameters/e900_poweroff_wol` 核对）。不放入永久启动参数，不自动启用。确认接口 UP、wol g、device wake enabled。
4. 在正常菜单基准，提前启动并验证 netconsole/持久日志，留存 boot_id、MAC、PHY/MAC/WOL 和挂载状态。只发一次 `systemctl poweroff`，先不发 Magic，观察至少60秒有无自行开机。若自行返回，停止，先解释原有 shutdown-return 问题，不把它记为 WOL 成功。
5. 必须从最终 shutdown 日志看到实验路径确实命中且 quiesce ret=0。ConnMan/关机服务可能先把接口 DOWN 或关闭 wake；若 guard rejected，不连续重试、不认定 BL/电路坏，先据日志定位具体前置条件。当前未为此盲改服务停止顺序。
6. 静默窗确实保持关机后，用有线 MAC 发一次受控 Magic 序列。验收需要新 boot_id、启动原因/固件 ETH 证据、真实网络通信与用户画面。ARP/ping/LED 单独不能证明原因。失败后靠用户 IR 或物理恢复，关机测试没有可承诺的 Linux timer 兜底。
7. 再做无包负对照、重复关机唤醒、IR 开机、普通重启和原有休眠 WOL。旧电视 HDMI 恢复、电源指示、eMMC CRC/IO 单列。完成前保留默认关闭，不自动写入正式 AML 基准。

未完成项：ARM 构建与新镜像；真实关机服务网络状态；PHY 供电/时钟；BL31 在 off/wake 后走重新开机；原有自动开机原因；真实 Magic/IR/画面回归。DDR 电源轨仍未测量。
