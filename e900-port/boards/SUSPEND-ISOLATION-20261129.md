# 休眠黑屏分层验证

## 已知接收端行为

用户确认：电视黑屏时换其它盒子也黑，单独重启电视后恢复；没有因此证明电视物理损坏或具体CEC/AVMUTE根因。旧编码器彩条无画面发生在该接收端异常背景，不能据此判盒子输出故障。

## A：legacy回调，不执行完整PM/CPU休眠

用户确认菜单正常并同意观察后，于build296 bootf371f657-d553-43fb-b035-e294810e1336执行现有early_suspend_trigger 1，返回后等1秒再0。无活动vdec。未执行systemctl suspend，没有设备suspend/late/noirq及arm_cpuidle_suspend。入口调用legacy全部handler，包括video、CEC、HDMI、vout、OSD和BT，不是只隔离了单个显示驱动。

时间：开始165.270s，early返回165.405s，late返回166.611s，日志late_resume done。trigger读回0，AVMUTE0、video_mute0、ready1、HPD1、1080p60。用户明确确认全黑。

结论：在该正常参考上，legacy回调组已足够复现；不需要CPU固件深睡或完整设备PM，也不需要systemd睡眠脚本。尚未区分哪个legacy回调；不排除完整PM还有独立问题，WOL也未通过。

远端原包：/storage/e900-build296/hevc-boot-uhs-wol/legacy-only-f371f657/{before.dmesg,after.dmesg,black.dmesg,result.json}。

注意手动入口会令sysfs_trigger=1，即使写回0后也抑制正常PM通知自动执行legacy链；必须重启后再进行完整休眠对照，不在当前boot直接测mem。

## 下一项约束

先请用户重启电视恢复并确认菜单；保存正常态后再选择单变量隔离。优先白盒确认各callback实际操作，不因“CEC有关电视”就直接认定CEC。需要新构建的callback隔离/日志应一次准备齐全；每轮从可比正常态开始，不在黑屏态连续叠加。当前未执行下一轮。

用户已确认电视重启后菜单恢复，同bootf371f657。白盒aocec_early_suspend只明确设置CEC_PW_STANDBY、保存mailbox和wakeup_reason；late只设POWER_ON。不能因此声称回调直接向电视发送STANDBY报文，异步收发仍待记录。fun_cfg=7f；该驱动sysfs置0调用cec_config并清逻辑地址，恢复原值调用cec_pre_init，故有受控临时隔离入口，但它不是跳过CEC callback本身。

下一矩阵B（待用户同意）：保存fun_cfg原值→置0→先确认菜单仍正常→相同manual early/late周期→记录CEC配置是否被异步重开以及cec_ll_tx是否有调用。若隔离未保持，不按CEC-off解释；如果仍黑且真正无CEC发送，只排除CEC报文作为本轮必要条件，不排除其它回调/物理HDMI信号。测试结束恢复原配置；配置恢复本身有初始化动作，单独记画面反馈。无论B结果如何，当前手动sysfs_trigger标记仍需重启才能回归完整PM默认路径。

CEC-off对照：用户确认关闭CEC后菜单正常，相同legacy周期593.921→595.263秒后用户全黑；CEC前后均0、function trace仅两个边界marker，cec_ll_tx零调用（2/2无覆盖）。随后恢复fun_cfg7f。此结果只表明该周期不需要cec_ll_tx发送调用，未宣称跳过CEC回调。

用户澄清电视早已重启且当前正常，因此uptime824～827秒文件hdmi-black-f371f657.json画面状态未确认，不能列作黑屏对照，已在元数据纠正。改为重新按用户正常参考采normal，触发一次legacy周期后立即采after，等待用户反馈再命名状态。

## 同boot正常→黑屏寄存器对照

用户明确确认当前菜单正常后，建立hdmi-pair-f371f657-895：先capture35个固定寄存器及HDMI属性，898.664秒开始legacy回调，early898.805返回、late900.007返回，再同方法capture。用户确认这次又黑。CEC保持7f；35寄存器和所采属性全相等。正常与异常配对有效，不把之前画面状态不明的824秒快照混入。

覆盖TOP reset/clock/BIST，DWC输入/packetizer/有效尺寸/GCP/AVI/force/PHY status/clock-disable/reset-request/lock/CSC选择与缩放，以及ENCP/路由/覆盖/VPP/OSD控制。未覆盖模拟PHY全部寄存器、CSC全部系数、线缆实际数据及电视内部状态，因此不能写成整条链路所有寄存器一致。

结论：本轮故障不体现为上述稳态配置差异，下一步应记录挂起/恢复瞬态写序列及间隔。runtime存在dynamic_debug，可使用现成reg_ops写日志，不需要先加新内核hook；需限定写函数、短时间启用并恢复原flags，保存有无日志覆盖/丢失。先电视恢复正常，未经回复不再次触发。

## AVMUTE、PHY单独对照与白盒顺序收敛

同f371f657，用户确认菜单正常后：AVMUTE-only1435.290→1436.293秒，读回1→-1，用户正常；PHY-only1554.234→1555.300秒，现有phy接口0→1，AVMUTE前后-1、ready1，用户正常。分别只证明这两项独立操作不足以复现，不能排除它们与其它操作的组合。

写日志轮1120.215→1121.772秒用户黑，原包序号1762..1996连续235条、reader无EPIPE；日志开关已恢复。缺少direct GXLX2 DWC写路径日志（hdmitx_wr_reg_g12a无pr_debug），不能称完整写值覆盖。HIU/VCBUS写捕获有效。

白盒实际顺序：hdmitx_early_suspend发送SET_AVMUTE，关闭PLL/PHY；late_resume在PHY仍关时执行MISC_HPLL_FAKE→cur_VIC=HDMI_VIC_FAKE→set_vmode_clk，使用3450000表；读EDID后set_disp_mode_auto→hdmitx_pre_display_init再次关PHY→正式set_dispmode：PLL4455000→encoder配置→PHY启用→hdmitx_set_hw，最后ENCP_VIDEO_EN=1。故没有证据表明临时PLL在本次PHY开启期间直接外送，降低其优先级。

随后late_resume调用HDMITX_LATE_RESUME→hw_reset_dbg：保存MC_CLKDIS/FC_INVIDCONF/FC_VSYNCINWIDTH，CLKDIS=ff→旧值，MC_SWRSTZREQ=0，FC_INVIDCONF=0→旧值，重写VSYNC宽度。此时PHY和ENCP已运行。MC头文件明确0触发reset pulse，因此这是已建立输出上的二次时钟/复位/输入配置扰动，稳态快照无法反映。正常mode-set本身也有复位，但与恢复末尾这组操作的位置/内容不同，不能混为一项。

下一项优先仅隔离末尾hw_reset_dbg，保持上游early及正式mode-set不变，或在正常菜单态独立复现该helper并观察。现有sysfs无单独调用此helper的入口；不盲用MMIO写其序列，也不把PHY-only正常宣布为PHY路径全部排除。若需源码补丁只加默认关闭的板限定隔离及写入观测，先交用户决定成本，不先做全面开关矩阵。当前盒子用户最后反馈菜单正常，无新操作。

## Linux0056：最小末尾复位隔离（尚未构建/部署）

补丁0056新增模块参数gxlx2_resume_skip_reset，默认false，0644；只有真实GXLX2 CPU、gxlx2_direct_hdmi=true且HDMI GXL profile同时成立时允许跳过。仅替换HDMITX_LATE_RESUME分支中的hw_reset_dbg调用，保留函数原实现、early挂起、AVMUTE/EDID/PLL/PHY/模式配置及其它control分支。目标板执行正常路径记录final reset begin/end，隔离命中明确记录skipped。不默认启用、不宣称复位多余或修好黑屏。

主机测试提取并执行补丁真实wrapper，覆盖256个CPU/transport/chip/开关组合及开关恢复；reset helper字节相同，hdmitx_cntl除这一调用替换外相同。ARM构建/真实显示待验。

构建选decoder + image，source_trace不需要，VDIN capture不是本次试验前置。部署必须使用配套内核/SYSTEM/DTB，不在现机热卸载HDMI模块。新构建先默认N验启动菜单，再从菜单正常参考运行一次既有legacy周期（正常对照）；电视恢复后只将运行模块中的gxlx2_resume_skip_reset设Y，再做同一周期。通过/sys/module/*/parameters/gxlx2_resume_skip_reset发现唯一实际模块路径，不能凭名称猜hdmitx/hdmi_tx模块。检查skipped日志确实命中，保持CEC/格式/一秒间隔不变；完成后恢复N。每次需要用户观察先取得回复，若黑屏停止并由用户重启电视。

若仅Y组恢复，证明末尾复位对该故障有贡献，仍需重复配对及完整休眠新boot验收；若仍黑则排除“跳过该helper足以恢复”的候选，不叠加其它开关。默认PM之前必须重启清除manual sysfs_trigger标记。物理测试未通过前不把本开关纳入常规启动配置。

本轮验证：52个无需位置参数的workflow主机检查全部通过，包括0054/0055/0056及补丁安装/缓存检查；快照解析器烟测通过。自写批量运行器随后把需三个位置参数的check-usb-roundtrip.py当无参测试调用，报参数不足，这是本轮调用器错误，不是产物打包失败；该真实FAT roundtrip本轮未重跑。完整ARM及实机仍待新构建。
