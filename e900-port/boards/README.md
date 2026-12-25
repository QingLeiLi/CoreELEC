# E900V21C 板级资料

板型为创维 E900V21C / 5800-2ATA411（P291），S905L3-B / GXLX2（CPU major 0x2a）、1 GB DDR3L、8 GB eMMC、UWE5621 Wi-Fi / 蓝牙。执行刷机前按 [同型号流程](../device-guides/E900V21C-GXLX2/交付与构建/04-同型号刷机流程.md) 核对硬件。

| 主题 | 入口 |
|---|---|
| 板级 DTS 与编译验收 | [DTS](gxlx2_p291_1g_e900v21c.dts) · [板级来源规则](BOARD-SOURCE-POLICY.md) · [校验脚本](../scripts/validate-board.py) |
| 当前功能和验证 | [状态与证据](VD1-VPP-CONVERGENCE.md) · [待办](TODO.md) |
| 运行介质与恢复 | [USB 部署](ARTIFACTS-AND-MANUAL-USB-DEPLOY.md) · [SD 救援](SD-RESCUE-GUIDE.md) · [AML 构建](../firmware/aml/README.md) |
| 驱动和寄存器 | [GXLX2 能力审查](soc-gxlx2/CPU-CAPABILITY-AUDIT-PLAN.md) · [显示链路](DISPLAY-CHAIN-ANALYSIS.md) |
| 诊断与原始记录 | [诊断基础](DEBUG-FOUNDATION.md) · [网络日志](NETCONSOLE-INIT-DIAGNOSTICS.md) · [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md) |
