# 新685/蓝牙Wi-Fi开启的首轮mem/Magic：未完成

用户明确要求“验证下wol”。同boot2d70637d，eMMC685、patched v4 BL，ETH supportsug/wakeg、链路up、wakeup enabled，Wi-Fi已关联/BTfaultN，tracernop。管理回程先固定到临时有线host route，避免旧轮Wi-Fi恢复故障造成误判。

准备首次尝试因gx_pm.e900_pm_timeout为0444只读0返回EPERM，尚未挂起；固件timer和trace回滚，临时route保留。第二次移除这个不可写操作，实际firmware time_out读回45，低频PM callbacks/suspend_resume＋slp_mgr_wakeup/hci_cmd_send_sync/sprdwl_suspend_resume_handle已开启，诊断timeout保持0，未换内核。

systemd唯一服务e900-wol685-once执行一次/sys/power/state=mem。发送器等待service launch后20秒，发送一次5包Magic，所有epoch见sender.json。此时没有实时PM入口日志，故不能先声称实际静默20秒/深睡已进。固件45秒是进入固件后兜底，不保证挂起/设备恢复卡死时能救回。

发包后及超过预期45秒窗口，有线.11/无线.102均TCP超时。用户说“绿了”，只作为指示灯反馈，未记录精确由红转绿时刻。**不能据此证明Magic触发退出，也可能挂起尚未进入/恢复未完。** 没有连续第二轮、没有追加Magic批次、没有按电源/自动重启/断电命令。

已询问用户电视菜单/方向键是否响应，回复前保留现场；当前没有取回after.trace/dmesg/returned.json，因此本轮不是WOL通过，也不以源码候选替代栈证据。若同boot恢复，第一件事读取service/trace与WCN/HCI日志，然后清临时route/trace/timer；若只能冷重启，不能假称RAM after trace已保存，先看脚本落盘文件是否存在。

白盒补充（非本轮根因）：BT marlin_sdio_write在HCI ACK的down_timeout之前还有TX sem_id无界down，部分失败分支不释放token；这是下一读栈/补全错误处理候选，当前未证明命中，不改BL/寄存器或直接重测mem。
