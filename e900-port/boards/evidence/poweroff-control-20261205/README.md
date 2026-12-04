# 单轮关机无包对照与Magic唤醒（2026-12-05）

用户已同意本轮systemctl poweroff、60秒无包观察和一次有线Magic。问题：Linux实际进入关机还是休眠；返回是否发生在Magic之前。

基准：boot24903584-0b07-4ed1-9b87-8fbe73303967，CoreELEC20261204061256，实际BL已在前轮只读匹配234935线刷包。SSH .11正常，有线100Mb/s、WOL g、device wake enabled。唯一预定参数变化：运行时e900_poweroff_wol从N设Y，重启复位，不写永久配置。netconsole本机UDP6666已收到现场验证标记，console loglevel临时从1升8便于记录，重启复位。

步骤：保存before；提交一次poweroff；SSH离线后60秒无包窗口；如自行上线则停止且不发Magic；否则5包间隔0.3秒，最多等110秒。SSH检测仅表明网络服务可达，不直接证明硬件睡眠。最终结合pstore Power down、新旧boot_id、PM记录及唤醒原因判断；PHY保电要求最终日志guard命中且quiesce ret0。无最终日志/无原因则明确缺口，不外推DDR掉电。失败不重复PM，等用户IR/物理恢复。

本轮未直接测量功耗/板级供电轨；不以灯色或SSH离线认定深睡。

## 实际结果

- 关机前boot24903584；本机接收过netconsole现场验证标记，运行时参数确实Y。持久配置、BL未改。
- UTC16:18:38.485收到实际关机请求标记；16:18:44.073 SSH离线。发送器GO时间16:18:33仅表示准备触发，不能当设备收到systemctl时间。
- 连续61.552秒SSH未返回；UTC16:19:45.625起发送5个Magic，最后16:19:46.841；16:20:03.445 SSH返回。离线窗口仅用SSH检测，不声称已物理测量断电。
- 新boot6428952f-8eb3-48af-ade7-f8270aed0fb0，uptime40.65秒；Kodi/ConnMan/BT active。启动后实验参数复位N，无永久参数残留；临时netconsole与loglevel随重启消失，主机接收器已停。
- 上轮pstore实际[888.076848] reboot: Power down；无本轮mem/freeze恢复。由用户授权systemctl poweroff到新的Linux启动，确认软件关机再启动，不能称浅睡/深睡resume。
- 明确异常：[887.567592] E900 poweroff WOL: guard rejected; original shutdown。所加实验PHY保留路径未命中，不能写成quiesce ret0。之前[886.674609] don't power down phy来自另一阶段，其具体效果和guard哪项失效需源码/新增细项日志核实，不能仅凭此锁定原因。
- 当前CEC wakeup_reason0、wakeup_data0，仍缺独立固件ETH原因。负对照+Magic后返回支持本轮关机WOL因果，但仅一轮，不报稳定验收通过。DDR/SoC电源轨及整机关机功耗没有测量。
- 画面/LED尚待用户反馈；没有追加重启/休眠。

原始before/after、gzip压缩pstore和新dmesg、netconsole及主机时间线一并保留。主机脚本含本轮固定路径/地址，是实验快照，不是通用工具。
