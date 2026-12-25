# A10-02 SDIO、UHS 与 Wi-Fi 绑定

2026-12-10，仓库基准 `126b06694b`。核对有效 Linux、无线固定包 `c9621e32c743ed37bdb54a60f8aa8b329b4bb56f`、run47465732933 的 DTB 与启动日志。无线源码包名为 uwe5631-aml，驱动和实机证据对应 UWE5621。

| 环节 | 有效板级合同及证据 |
| --- | --- |
| SDIO 主机 A | `/sdio@d0070000` 一直使用 `amlogic, meson-mmc-gxl`，不同于 eMMC C 的 2a/V3 专用绑定。两层频率上限均 50 MHz。子节点 4-bit、SD HS、non-removable、keep-power、SDIO IRQ，默认 caps 无 UHS；函数 1 的 compatible 是 `sprd,unisoc-wifi`。 |
| 板级供电/IRQ | `aml_wifi` 的 X6 高有效、X7 high-level；BT reset X17，与 Wi-Fi 共享 SDIO 路径，无独立 host-wake GPIO。MMC 的 SDIO IRQ 能力与模块的外部 GPIO RX IRQ 分开观察。另一轮有线唤醒后，日志显示外部 IRQ47 的 high/type4 重放返回 0，同时收到 BT ACK 和 Wi-Fi 设备恢复。 |
| 装配与枚举 | 镜像 `e900-unisoc.conf` 主动加载 sprdwl_ng，依赖拉起 uwe5621_bsp_sdio。归档依次出现 WCN probe/Wi-Fi power-on、约 7.36s 的 4-bit/49.8MHz High Speed 卡枚举、`wcnmodem.bin` 下载、`wifi_56630001_3ant.ini` 和 wlan0。更早同 boot 的 CMD52/8 超时发生在成功枚举之前，不能据此判最终启动失败。 |
| 无线可用性 | build295 同 boot 在 5GHz 关联、取得地址，并实际通过绑定 wlan0 的网关/外网及局域网传输。run47465732933 证明自动绑卡和接口创建；此轮未单独证明联网。扫描挂住后只重启 supplicant 的同 boot 对照已记录完整内核通知，不能与 AP 残留/固件 assert 或热重装故障混为同一原因。 |

[实际启动原始日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz) · [首次 Wi-Fi 通信证据](https://github.com/QingLeiLi/CoreELEC/blob/712f491d4ae5989260ba9b40b751713fc93a9002/e900-port/boards/BUILD295-WIRELESS-20261129.md) · [扫描对照](../evidence/radio-scan-convergence-20261202/README.md) · [外部 IRQ 恢复](../evidence/emmc-v3-resume-20261203/README.md)

## UHS 选择、降级和生命周期

- **历史 SDR25 试验未进入 UHS。** build296 的独立 SDR25@50 DTB 实际读到 timing 0、400 kHz、4-bit，尽管固件 ready 且能联网。0054 使 2a 通过 CCCR 快档能力补出低档，并对零 BSS 的 SDR12 提交 host timing/clock。主机真实选择函数已验证 SDR25/50 MHz、SDR12/25 MHz 和 1024 组其它 CPU 不变；仍需在匹配源码的新镜像上测真实 SDR25。另以 DDR50-only host 与 SDR50-only card 的模式矩阵确认，即使包含 0054，没有共同档时仍可能返回 0、送出 BSS=0 并留在 400 kHz。当前正常 DT 及 SDR25 试验 DT 不走这个组合。
- **调谐与信号电压。** 0051/0052 收敛 GXLX2 SDIO 调谐，避免 DAT1 溢出相邻字段，选窗口后须再通过 40 次 CMD19 数据验证；失败恢复 DELAY/ADJUST，并保留可见的频率选择。SDR50/104 调谐失败走移除/错误返回，现有路径不会自动重协商到已验证 SD_HS。SDIO 电压回调的成功返回不包含真实切 GPIO，软件 ios 1.8 V 不能作板上电气证据。继续按 SDR25→SDR50→SDR104 分档，保留 50MHz 非 UHS 默认。
- **驱动注册与热卸载。** 12-05 曾见残留 AP 与固件 assert，旧 BSP 热卸载后重载遇 already registered/-16，再有 Oops。无线0009 针对源码的独立生命周期缺口：AML 普通上下电时可保留实体卡，但最终退出先停 worker、注销 SDIO driver，再清 GPIO 与数据；注册失败也回收 scan wakelock。主机检查通过。该改动晚于 run47465732933，尚无新模块实机卸载/重载证据，且不能据此归因或宣称修复此前的 RF assert。[热点与重载原始记录](../evidence/wifi-ap-recovery-20261205/README.md)

复跑 `check-sdio-tuning.py`、`check-sdio-uhs-modes.py`、`check-sdio-driver-lifetime.py` 与 `check-wcn-irq-restore.py` 均通过。有效 `sdio.c` SHA-256 `6364294e5bfd05978a48b165e5e222aa570b19dbc63385671c988a2e749f1704`，`aml_sd_emmc.c` `7f45f7f0845713747b9a9a804072d5ce6375c587d93a311b39ccdb123d01b752`。本轮只更新证据与待办。下一 A10-03 核有线 Ethernet/PHY、双网接管与有线唤醒入口，0067 独立验收。
