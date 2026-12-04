# 旧电视挂起锁黑：PHY提前关闭的源码对齐与验收

**2026-12-04更新**：61df实际编译的0062已在旧电视真实mem/Magic对照中命中；默认N黑、恢复TV正常参考后仅改Y单轮画面正常。尚未连续复验、仍默认off；详见[本轮证据](evidence/todo-onsite-20261204/wol-preoff/summary.json)。以下保留原实现/计划，不当作当前未部署状态。

2026-12-03。当前盒子仍为68570169，未部署本页的新补丁、未追加挂起/重启。一次本地成功见[原始证据](evidence/tv-phy-preoff-20261203/README.md)。

## 已知事实与实现

同boot423、KOA0030电视、1080p60/444/8bit/SDR：不预关PHY的legacy挂起/恢复黑屏；独立重启电视恢复正常后，原生phy=0再legacy挂起/恢复，用户确认正常。仅一次成功，不能写成PLL根因、可重复修复或完整WOL通过。

0061的 `gxlx2_suspend_phy_first` 在HDMI回调内部、AVMUTE之后才提前关PHY，与上述试验不等价，保留为以后缩小窗口的独立隔离，默认off。

0062的 `gxlx2_suspend_phy_preoff` 默认off，只有GXLX2 + direct HDMI板属性 + GXL传输类型才注册/执行。注册在HDMITX_Meson_Init之后，保证hwop已初始化；额外early_suspend回调level=INT_MIN，在原有整个legacy回调组之前调用同一个MISC_TMDS_PHY_OP/TMDS_PHY_DISABLE操作。begin/done日志夹住唯一操作，不增添PLL、AVMUTE、EDID写或等待。remove在hwop teardown之前注销，走调度锁等待正在执行的回调。没有新增resume回调：原HDMI mode-set恢复PHY，避免提前打开尚未完成配置的链路。

固定版本lgcy_early_suspend源码证明：注册按level升序、suspend正序、resume逆序；重复suspend/resume受already_early_suspend保护。手动sysfs写会将sysfs_trigger永久置1，读回0仅表示early_suspend_state，**不表示自动PM调度已恢复**。因此legacy试验和真实mem/WOL之间必须重启，不能直接接着测。

0062只对齐“早于整个legacy组”的边界；用户态PHY关闭与内核回调的精确间隔/并发仍不完全相同，ARM构建与硬件结果不能由主机测试替代。

## 主机验证

- 新增固定revision的PM调度源码fixture，从本地源码tar提取，与GitHub同revision目录给出的Git blob SHA逐字节核对，并登记SHA256。
- check-hdmi-preoff.py执行实际新增回调及原始register/unregister/early_suspend/late_resume函数。GNU89/99，64种family/direct/chip/switch组合各两轮：PHY先于后续回调、默认/非目标零新增写、重复调用抑制、逆序恢复、挂起期间切开关不新增恢复写、注销后不执行。
- 原HDMI suspend/resume函数逐字相同；仅目标板增加独立回调，不重排其它回调。
- 全补丁顺序、decoder安装、已有0061/末尾reset检查、缓存复用检查均须通过后提交；ARM/硬件待验。

## 下一构建与实验（尚未执行）

构建 **decoder + image**。新开关是内核module_param，不是Actions新增checkbox。保持现有VDIN/source_trace选项即可。完整配套产物按已有内部安装流程部署，不能只换FAT里的e900-Image而忘记当前raw boot入口。

1. 新启动确认有线SSH稳定、Kodi正常、WiFi/BT起始无故障、存储无持续CRC/IO错误；用户明确确认菜单正常再操作。固定这台电视、1080p60/444/8bit/SDR，保持0061关闭。先只读查找 `/sys/module/*/parameters/gxlx2_suspend_phy_preoff`，确认新参数确实存在，默认N；不得把运行685上的手动脚本当新源码。
2. 仅将0062参数设Y，读回Y；不再运行用户态phy=0，以免掩盖内核回调缺失。一次legacy 1→等待1秒→0。保存同boot前后HDMI格式/ready/HPD/AVMUTE和dmesg；必须看到preoff begin/done在原legacy其它回调之前，用户确认画面。任一guard/日志缺失即无效；黑屏立即停止，不叠加试验。
3. 第一轮有效且画面正常后，经用户同意再追加两轮。每轮有正常参考和反馈，记录连续三轮；不重做已知会锁黑的off对照。保留首次成功原始基线，后续若要精确归因PLL/AVMUTE，另立单变量对照。
4. **重启清除manual sticky**，重新取得正常参考并设0062=Y、0061=N。真实mem/WOL仅一轮，使用已有单写工具、预先验证的定时兜底/日志接收和有线路由保护；Magic时间与实际sleep/returned关联。核对PHY日志顺序、实际睡眠、WOL提前返回、有线SSH及用户画面。WiFi/BT/存储错误分别验收，不混作HDMI修复证据。
5. 任一轮黑屏、无法取证、无线/存储基线异常就停；不强制多次PM或复位。旧电视锁黑恢复需要电视断电重启，必须事先确认用户可协助。WOL通过后再单独验证12bit与其它显示器，不能提前宣称所有格式/接收端兼容。

新源码默认仍off；待上述验收后才决定正式启用范围。当前运行状态未被本次代码工作改变。
