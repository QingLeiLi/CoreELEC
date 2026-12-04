# 关机、DDR 与 WOL：只读核对

2026-12-04。未连接盒子、未改变 BL、未触发关机。核对的是本项目借用的 BL 固件与当前维护补丁，不把社区通用板的电源接线当作 E900 接线。

## 已确认

- BL30/BL301 使用片上 SRAM：本项目解析的 BL30 基址 `0x10000000`、BL301 `0x1000a400`，原任务初始化的栈位于 `0x1000cd80..0x1000d37c`。具体 loader/task 证据见 `../firmware/wol/README.md`。因此维持这部分代码运行，不要求外部三星 DDR 保存代码、栈或 Linux 状态。主 A53 上的 U-Boot 不需要一直运行来等待 WOL。
- 本轮重读实际借用 BL301，SHA256 `88be586b27da016b6cb460c03d6c27e6e410bf28c34ecb2297190ef933e0c549`。原唤醒源回调 `0x1000a770` 对 `suspend_from==0` 返回 mask `0xd4`，非零返回 `0x1d4`；两者均无 Ethernet source bit9（`0x200`）。反汇编保存于 [原始读出](evidence/poweroff-audit-20261204/bl301-readonly.txt)，literal pool 按数据解析。
- 当前 `firmware/wol/bl301-sources.S` 仅在 `suspend_from!=0` 增加 bit9。因此休眠的 mask 变为 `0x3d4`，关机仍为 `0xd4`。这是一项明确保留的边界，关机 WOL 不能沿用休眠验收结论。
- 社区本地 `community-bl301/arch/arm/cpu/armv8/gxl/firmware/scp_task/suspend.c` 明确写明 `suspend_from` 的 1=休眠、0=关机；源码只用来辅助解释调用约定，不证明借用 BL 的所有板级供电行为相同。
- 内核现有 Ethernet shutdown 走 `meson6_dwmac_shutdown()`，有 PHY 时调用其 `remove()`；`internal_phy_remove()` 清链路中断，并对 PHY 寄存器 `0x18` 写 `value|1`，没有 suspend 路径里的 `support_internal_phy_wol` 保留分支。源码副本位于项目旁 `coreelec-audit/wol-source/`。其中模拟电源关闭另受 `is_internal_phy` 条件限制，不能仅凭 DTS 名字认定该分支已在实机执行。

## 没有确认的事

**不能据此声称本板关机后 DDR 已经断电。** SRAM 能独立运行与板级 DDR 电源实际关闭，是两件事。BL301 回调注册及开关回调已读出，但本轮没有完成全部 GPIO/PWM 调用的板级电源网映射，也没有完整核对 BL31 的 DDR 关机实现；社区 generic GXL 参数不能替代这些证据。最终电源轨是否为零，仍需原理图或测量。

休眠保留 DDR 内容以恢复原 Linux 会话；若实现 DDR 断电的关机唤醒，必须重新启动 Linux。两者都可保留 AO/M3/PHY 所需的部分电源与时钟，不能把整个 SoC 当作一个电源域。

## 下一步边界

要适配关机 WOL，至少同时处理内核 PHY shutdown 保留、BL 关机唤醒源及等待分支，再核对板级 PHY 电源/时钟；不能只改唤醒源 mask 就写 BL。DDR 断电作为独立目标，先追 BL31 与板级供电控制，再用电气测量验收。当前继续使用已验证的休眠 WOL 更稳妥。

用户此前物理拔电的那次不属于关机 WOL 试验，不记作失败。此前 `poweroff` 后自行返回启动的现象仍是独立未解释项，不能归因于 WOL 或 DDR。
