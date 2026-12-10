# A5-03 HDMI 芯片分发与热插拔

源码为固定 CoreELEC 4.9 内核加至 0067 的补丁。归档 run47465732933 的 DTB 与内核配置选择 `/amhdmitx`、`ic_type=3`、`amlogic,gxlx2-direct-hdmi`、`CONFIG_AMLOGIC_HDMITX=y` 和 legacy early suspend。Makefile 选择 `hdmi_tx_main.c`。归档证据用于定位运行分支。[实际 DTB 属性、配置、源码哈希与脚本对照](../evidence/a5-03-hdmi-dispatch-20261209/source-dt-monitor.json)

| 环节 | 核对结果 |
| --- | --- |
| 设备身份 | `amhdmitx_get_dt_info` 用 DT `ic_type` 填 `chip_type`。probe 仅在真实 CPU 2a 且 HDMI 类型 GXL 时接受直连属性。GXL 是本驱动的枚举值 3，G12A 是 10，均独立于 CPU major ID。 |
| TOP/DWC 访问 | `init_reg_map` 复制 GXL 默认 map，再替换 DWC `0xda800000+0x8000`、TOP `0xda808000+0x4000`。普通 TOP 按字索引，TOP 的 `0x2000–0x365e` 区间和普通 DWC 按字节索引。访问器名带 `g12a`，由板级直连属性显式选中。带安全标签的地址仍经原 SMC 路径。 |
| 模式设置 | `hdmitx_set_dispmode` 检查 VIC，依次处理 SCDC、HPLL、ENCP/ENCI、PHY 和 HDMI TX IP。HPLL 与 PHY mode 分派用设备 `chip_type`，本板命中 `set_gxl_hpll_clk_out` 和 `set_phy_by_mode_gxl`。独立 HHI 映射仍取默认表。 |
| 挂起与唤醒 | 0062 在整个 legacy early-suspend 回调组之前关 PHY，默认开启且有板级 guard。0061 在常规 HDMI 回调内部、AVMUTE 之后提前关 PHY，默认关闭。常规回调仍按 GXL 的 HHI PLL bits 28/30 顺序操作。PHY 关闭代码写 HHI CTRL0/3/5。0056 末尾 reset 跳过开关默认关闭。单次旧电视 mem 恢复在运行时开启 0062 后成功，实际唤醒源和连续性仍缺证据。[PM 对照](../evidence/todo-onsite-20261204/wol-preoff/summary.json) |
| HPD 中断 → worker | TOP 状态 bits1/2 分别为升/降沿，同报时读 HPD GPIO 仲裁。IRQ 先 ACK，随后更新内部事件和 `rhpd_state`。升沿启 PHY bandgap 并将 plug-in worker 延后半秒，降沿立即排 plug-out。`hpd_lock` 期间中断仍 ACK，但跳过这段 HPD 派发。 |
| worker → 模式与通知 | plug-in 读 EDID、选 HDMI/DVI，本板走 GXL 的 I2C reactive 分支，调用 `set_disp_mode_auto`，最后发布 `hpd_state=1`、extcon 和 uevent。常规 plug-out 清 ready、关 PHY 和清 EDID；当 systemcontrol 未启用且 U-Boot 已输出时，走保留原输出、设置 AVMUTE 的分支。后续同一电视可清 AVMUTE，换电视进入清包分支。 |

## 晚接 HDMI 的两个可证边界

1. **`ready=1` 可与模式设置失败同时存在。** `set_disp_mode_auto` 初始清 ready。前置条件失败会提前退出，但若走到 `hdmitx_set_display`，随后即使返回负值，公共尾部仍置 `output_blank_flag=1`、`ready=1`。HPD worker 忽略函数返回并发布接入通知。连线状态可用于判断插拔，但不能用 ready 证明模式设置、有效像素或 Kodi 已重枚举。现场未记录该函数的返回值，暂不把这点归为已证故障根因。
2. **CoreELEC 监控脚本只运行一轮。** `kodi-aml-hdmimonitor.service` 以 simple unit 在 Kodi 之后运行脚本。脚本仅在同时看到 `disp_cap` 空、HPD 为 0 时进入轮询。任何一项先改变即退出循环，若曾记下断开则执行一次 Kodi restart。用实际脚本模拟五组系统文件输入，确认 HPD=1 且 EDID 未到时可能提前退出，若此前曾进入等待也可能过早 restart。该试验只验证脚本分支，尚无当次故障的 unit 运行时序。

既有同 boot 对照中，故障时内核报告 1080p60、HPD/ready 均为 1，而 Kodi 报 1280×720@0，应用截图全黑。维持接线、只重启 Kodi 后，应用和用户画面一起恢复。这支持优先追模式发布→能力列表→Kodi 探测及重建。若后续数据证明 Kodi 已重建出正常应用画面而电视仍黑，再核同次 PHY、AVMUTE 和接收端状态。[晚接 HDMI 对照](../evidence/hdmi-late-connect-20261205/README.md)

复跑 HDMI preoff、suspend-order、resume-reset 三项现有主机检查均通过。当前范围的寄存器分发保留 GXL PHY/PLL 与板级直连访问。下一批 A5-04 对照 `disp_cap`、模式发布与 Kodi 探测/图形上下文入口，再处理晚接失败。硬件复测与 0067 验收仍按现有台账安排。
