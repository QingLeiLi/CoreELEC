> 2026-12-03更新：用户重新研究原电视兼容，实际固定8bit的legacy显示恢复仍黑；旧8/12bit差异尚未闭环的事项已补一次失败对照。下一默认off的PHY先于PLL关闭候选，不重复末尾reset隔离。见[最新证据与停点](evidence/tv-8bit-20261203/README.md)。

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

## 无需重编译的单指令隔离（已部署，等启动验证）

用户同意后基于现用Image296原SHA7ee80224…，结合现场_text=ffffff8009080000及hdmitx_cntl=ffffff800993aef4反汇编，发现reset已inline。仅文件offset8bafe0处b.ne→b（21fbff54→d9ffff17），argv=EARLY在更早分支已跳走；非LATE原本跳epilogue，只有LATE原本fall-through进入reset，因此该单指令恰好跳过末尾reset与其printk，不影响其它cmd/early路径。新SHAae521a7f…、原镜像长度29007880不变，除4字节槽外全部相同。详细[provenance](evidence/build296/extended-regression/resume-reset-binary/provenance.json)和反汇编已保存。

独立内核/flash/e900-Image296-no-resume-reset，三个入口增加e900_resume_reset_trial=1并指向该内核，SYSTEM/initrd/DT不变；原内核保留，原入口备份/storage/e900-build296/resume-reset-binary。部署读回成功，FLASH剩71778304字节、重新只读挂载，无eMMC/env写。按用户同意sync/reboot，先待新boot/marker/菜单；还没有新内核休眠画面结果。回退复制三个备份脚本回FLASH后正常重启即可，不能用本测试内核开展其它验收。

## 单指令跳过末尾reset：仍黑，候选恢复方案未通过

测试内核新boot20d89b99-a8ac-45d4-ac04-25945c5a3a61，cmdline确认独立内核和trial标记。用户确认启动菜单正常后，一次相同legacy周期84.196→85.511秒，CEC7f，正常返回、trigger0、AVMUTE0；末尾swrstzreq日志确实消失，符合分支绕过。用户明确反馈黑屏。结果：单独跳过hw_reset_dbg不足以避免本故障，不把0056开关默认启用或声称它修好了问题；不能排除复位在其它条件的作用，也不能继续把它列作本轮优先恢复方案。

随后恢复三个原始启动脚本（不覆盖原内核），下次启动回原Image296；当前运行仍为临时内核，尚未重启。下一测试前须回原内核并确认电视正常，防止叠加变量。下一待分析应为关闭PLL及信号/静音/恢复mode-set组合；单独AVMUTE和PHY通过不等于组合通过，不直接增加更多开关。远端原包/storage/e900-build296/resume-reset-binary/trial-20d89b99，结果摘要已入仓库。

## 第二显示器对照：正常恢复（不能忽略8/12bit差异）

原电视故障态单独PHY重启157.326→158.364秒未恢复，用户明确“没有”，区别于正常参考上的PHY关开不致黑。之后用户更换显示器并重上电、拔网线，Wi-Fi102可访问。新boot393409f2-9d05-40ad-9c7a-b1fc555ee452，原Image296恢复、无binary trial标记，sha匹配，CEC7f。

AOC Q27P1B（EDID manufacturer AOC/product2701），1080p60/YUV444/8bit/SDR，原电视为1080p60/YUV444/12bit。用户方便观察后先采normal，再执行完全相同legacy周期162.849→164.167秒，normal/after35寄存器相同；用户确认恢复正常。一次通过，不是完整CPU休眠或WOL通过。

有意义结论：原版内核legacy链在另一端点/格式组合可恢复，不是所有显示器均必然失败。不能纯归因某品牌，因为色深也变；线缆是否相同尚未核对。下一最小矩阵回原电视、同线同分辨率仅强制8bit，建立正常参考后再周期，对照原12bit失败。如果8bit正常，则进一步定位深色恢复/时序；若仍黑，则显示器/其它能力差异仍是候选。待用户切回电视并确认方便，不自动改当前AOC配置。

原始EDID/config/normal/after/dmesg位于/storage/e900-build296/hevc-boot-uhs-wol/second-display-393409f2-114；摘要入evidence/build296/extended-regression/second-display/result.json。当前AOC菜单正常，manual sysfs_trigger已置1，完整PM前仍需重启清理。

## Wi-Fi WoWLAN首轮：配置成功，系统先于发包返回

用户指定只测网络唤醒且无网线。现场iw声明magic packet支持，原先disabled；重启清manual标记后新boot81b41c7b，iw phy phy0 wowlan enable magic-packet返回0并读回enabled。用户确认菜单正常后执行systemctl suspend；Mac延迟15秒向无线MAC48:7e:48:12:8e:eb发送10包（广播31.255:9）。

注意systemctl命令07:47:06返回只是提交完成，不是resume；真正服务07:47:07启动、08执行、11返回。kernel PM exit为07:47:11.577UTC，首包07:47:13.423UTC，故本次没有包触发唤醒的证据，WoWLAN未验通过。不继续盲目重复，先查平台休眠返回。原始service/dmesg/prepare留/storage/e900-build296/hevc-boot-uhs-wol/wowlan-81b41c7b，本地sender与摘要入evidence；屏幕恢复待用户反馈。

## 休眠入口白盒与返回值临时镜像准备

用户确认AOC菜单正常，授权只读查休眠。当前arm_idle/menu驱动已注册，cpu0 state1 system-sleep-0存在（usage0），DT唯一参数0x20000，gx_pm选择index1，arm_cpuidle_suspend/psci_cpu_suspend_enter存在。CONFIG_AMLOGIC_MODIFY=y扩大PSCI type mask为0x30000，实际Image反汇编也使用30000测试上下文丢失，不能套主线单bit规则说20000非法。psci_cpu_suspend_enter对该state走cpu_suspend(index,psci_suspend_finisher)，finisher传state与cpu_resume入口；只有实际返回值才能区分直接失败与成功后立即唤醒。

旧meson_gx_enter反汇编确实在BL arm_cpuidle_suspend后执行wake-up printk并mov w0,0，无条件掩盖结果。准备独立Image296-suspend-return，仅offseta58280处ADRP→B原epilogue（c0410090→f7ffff17），保留调用返回w0，跳过wake-up printk及强制成功。源/目标SHA和原反汇编保存在trial-build296/suspend-return-binary；未部署，未重启/再次休眠。它传出Linux errno，不是原始SMC码，也没有修改PSCI参数或调用方式。

后续若用户方便，独立文件/原入口回退方式部署并重启，再启用WoWLAN、一轮受控mem，读取PM/sysfs/journal的真实错误。若ret0仍立即返回才进一步追真实唤醒源；若-EOPNOTSUPP也不能直接当固件“不支持”，cpu_suspend在finisher返回0但未经resume路径时同样转换成该errno。

用户确认方便后已部署独立e900-Image296-suspend-return（SHA39e69181…），原入口备份/storage/e900-build296/suspend-return-binary，原Image296不覆盖；FLASH剩42762240字节，恢复只读，无eMMC/env写。执行sync/reboot，Wi-Fi重新上线，等待菜单正常确认后才下一轮休眠。

## 返回值探针实测：失去响应，错误码尚未取到

新bootd73f4d0c-c737-4bd7-b884-da22d9ac492c，cmdline确认为suspend-return内核；用户确认菜单正常，WoWLAN magic-packet开启。07:55:53.519UTC提交systemctl suspend，07:55:55.743返回0只是作业提交，不是内核返回。Mac首包07:56:03.225UTC，共10包；随后Wi-Fi无响应。用户反馈AOC黑屏、红绿灯亮，按要求接网线后11/102均不可达，短按遥控电源也无恢复；一次有线Magic Packet恢复5包后仍无SSH。

尚不能判定成功深睡、固件卡死、内核崩溃或恢复失败；未取得实际返回码，不能按失联推断errno。原始before.dmesg/result.json已在/storage/e900-build296/suspend-return-binary/trial-d73f4d0c保存，但休眠后的日志未远程读到。准备结束本轮，需用户断电10秒重上电后立即保存pstore与上次systemd journal，再恢复原启动入口，不继续自动休眠。临时探针启动入口尚在，原内核文件保留；只要正常启动即可远程撤回，不需要烧录。

## 返回值探针断电恢复后取证：无持久后段日志

用户断电上电后新boot1ffc82d8-45f2-4d92-b12a-44fad242d3d3，有线11及无线102恢复。当前仍suspend-return内核。pstore空；journal --list-boots仅本boot，-b -1明确无persistent journal。上轮trial-d73f4d0c/result.json只保留systemctl作业提交结果，没有实际PM返回码。因此无法据当前资料判定深睡、panic、恢复挂起或systemd后续处理，不能报告特定errno。

已恢复三个原启动脚本，原内核不覆盖，下次正常重启回Image296；当前运行尚未切换，不自动再次休眠。后续前置应是可跨断电保存/远端接收的日志方案，且返回值传播本身会影响PM调用者行为，不能当完全无扰动探针。若做下一版优先记录返回值同时维持原行为，再单独测试错误传播，不能在缺日志时反复将用户置入不可唤醒状态。

远端恢复证据目录/storage/e900-build296/suspend-return-binary/recovery-1ffc82d8。当前现场网线仍接，显示待用户确认，WOL/WoWLAN均未通过。

## 恢复后补日志：有线netconsole接收已验证（未再休眠）

用户确认1ffc82d8菜单正常，随后只设置日志。沿用电脑既有UDP6666接收器PID8859（trial-build279/netconsole.log），没有杀旧服务或覆盖日志。盒子netconsole模块此前未加载；eth0 carrier1/IP11，电脑36/MAC88:66:5a:40:f7:46。尽管普通IP路由到电脑走wlan0，netpoll通过明确eth0/本地IP/目标MAC发送，无路由修改。

加载runtime模块参数6665@192.168.31.11/eth0,6666@192.168.31.36/88:66:5a:40:f7:46，printk console级别1→7（原值已备份/storage/e900-build296/suspend-return-binary/netconsole-setup.json）。电脑实际收到了uptime217.690秒E900_WOWLAN_LOG_READY no_suspend_performed，确认当前有线日志链路可用。

局限：eth0设备PM停下时netpoll可能不可用，不保证CPU固件/IRQ关闭或网卡挂起期间日志，不能再承诺这就一定能看到全部返回。未重启、未休眠、未修改显示。当前仍运行suspend-return内核，原启动入口已恢复；netconsole仅runtime，普通重启后需重新挂接。默认未持久更改journald，不能说已有跨断电journal。后续先选择“日志记录但保持原返回语义”的探针/源构建，避免把错误传播和故障现象混淆。

## 仅记录、不传播返回的二进制探针

离线基于原Image296生成suspend-log-only，SHA3e8cfbe6…；修改5个指令槽和原wake-up格式字符串，不扩大镜像。原函数已保存x19；合法state判定后，复用x19保存新格式地址（callee-saved），省去原entry printk；CPU调用仍读取同一max_idle_lvl，原BL不变。调用返回后mov w1,w0，mov x0,x19，沿原printk调用打印gxbb_pm: ret=%d，随后原mov w0,0/epilogue均保持。格式参数ABI与signed int核对，未改PSCI/SMC参数/电源操作。这避免“传播errno改变PM后续路径”这一变量，但printk仍有时序开销。

原计划因删除FLASH旧测试副本及改入口被审批拦截，未执行。用户明确“确认”后才重新部署；只删除闲置no-resume-reset的FLASH副本（同SHA数据区备份存在、原入口无引用），原版Image296与数据区备份保留。新测试入口独立e900_suspend_log_trial=1；原脚本备份/storage/e900-build296/suspend-log-only-binary，尚待新启动/网络console验证及菜单确认，不自动休眠。

## 日志探针实测：真实返回-EINVAL（-22），0秒睡眠

新boot26090a27-3b13-48eb-a1f9-d80eab5b4ad9已核对log-only内核和netconsole marker，用户确认菜单正常；iw WoWLAN magic packet启用。一次完整systemctl suspend。恢复后SSH可读dmesg：98.891710秒gxbb_pm: ret=-22，同一刻Suspended for0.000秒；PM exit08:12:22.572UTC，首无线Magic08:12:27.285UTC，明确先失败返回再发包。该值来自原arm_cpuidle_suspend返回w0，而非systemctl提交状态。服务success因探针保留旧强制0语义，不是睡眠成功。

当前首个实际错误边界为PSCI CPU suspend调用链，网络唤醒本身无法在未睡眠状态验收。-EINVAL的来源仍需区分：psci_to_linux_errno把INVALID_PARAMS/INVALID_ADDRESS及未识别状态均映射-EINVAL；不能仅据-22改DT、SMC或恢复地址。state20000的Amlogic mask合法性仍成立。cpu_suspend把finisher0直接返回变成-EOPNOTSUPP，不是当前-22。

netconsole记录了PM前后部分但网卡挂起期间缺ret行；真正ret由恢复后dmesg保存，不能宣称外部日志完整覆盖。原包/storage/e900-build296/suspend-log-only-binary/trial-26090a27/{before.dmesg,after.dmesg,suspend-service.txt,result.json}；电脑额外trial-build279/netconsole.log。当前尚等画面反馈，不再重复休眠。

## 原始PSCI状态探针准备（未部署）

用户确认本轮恢复菜单正常。只读核对DT method=smc、compatible arm,psci-0.2，代码初始化native64 CPU_SUSPEND ID，finisher从CPU per-state数组取state/index1，并通过virt_to_phys(cpu_resume)传恢复入口。CPU1/2/3关核成功只证明其它PSCI操作有效，不能证明CPU_SUSPEND参数受固件支持；不盲改为32位SMC或替换BL31。

基于log-only内核准备独立suspend-raw-status：只额外改psci_cpu_suspend映射处2指令（775090跳原epilogue、7750b8强制-EINVAL改NOP），保留CPU_SUSPEND调用及参数、保存恢复寄存器、gx外层强制0行为。预期非零原始固件状态沿cpu_suspend传到现有gx日志，区分-2 INVALID_PARAMS与-9 INVALID_ADDRESS等；若看到-95仍需注意cpu_suspend会把finisher直接返回0转换成-EOPNOTSUPP，不能把所有值都当原始SMC。此探针改变该wrapper的errno语义，属于受控诊断非正式修复，仅一次受控mem，不作为常规固件。

独立文件trial-build296/suspend-raw-status-binary/e900-Image296-suspend-raw-status，SHA59234057…；尚未部署、未重启、未再次休眠。详细反汇编与manifest入证据。下一部署若空间不够，先征得用户允许清理已备份闲置FLASH探针，不自行删除。

用户允许后上传raw-status探针，部署只清理已备份且无启动引用的旧suspend-return FLASH副本。保留原Image296、当前log-only及数据区备份，原入口备份/storage/e900-build296/suspend-raw-status-binary。下一步重启先确认菜单/有线日志，尚未再次休眠。

## 原始PSCI结果已取得：INVALID_PARAMS（-2）

raw探针新boot637437da-9e74-4b01-ad46-e35a53e20aae，用户确认菜单正常后一次mem。106.851934秒gxbb_pm ret=-2、Suspended for0.000秒；PM exit08:19:44.795UTC，首Magic08:19:49.744UTC。raw非零返回在cpu_suspend沿错误路径原样返回，结合只绕过psci_cpu_suspend映射的补丁，当前可判原始PSCI状态为PSCI_RET_INVALID_PARAMS，而非只看到Linux-EINVAL。服务success仍是原gx强制成功，不是睡眠成功。

定位到固件CPU_SUSPEND请求被参数检查拒绝；尚未确定具体是state、函数号约定、恢复入口/上下文要求，固件也可能将多项验证统一返回INVALID_PARAMS，因此不能据此绝对排除地址相关条件。下一步先查原安卓DT/bootloader对应休眠约定和公开固件实现，再设计单变量验证，不无依据轮换SMC或换U-Boot。WoWLAN与有线WOL仍未通过。当前未再修改寄存器/发起下一轮，画面反馈待用户。

原始日志/storage/e900-build296/suspend-raw-status-binary/trial-637437da，摘要及sender入证据。电脑netconsole在设备PM停网卡阶段仍有间隙，原始ret由恢复dmesg取得。

## 同安卓底包找到候选state差异：10000 vs 20000

用户确认AOC本轮经历黑屏后正常恢复，显示链路不再作为本轮优先故障。离线对照早前提取的E900V22E-YYFROM已root安卓内核3.14.29（unpacked SHA4e1b1bcb…；manifest/提取来源在coreelec-audit/android-video190）与本机底包DTB。

Android DT声明arm,psci、method smc、cpu_suspend=c4000001，CPU节点没有本CE的idle-states。实际meson_gx_enter在ffffffc0017ff090明确mov x0,10000→cpu_suspend；cpu_psci_cpu_suspend转__cpu_suspend→psci_suspend_finisher；后者在ffffffc00108ba04明确mov w0,10000，通过psci_ops.cpu_suspend传state和cpu_resume恢复地址。这个常量来自与当前安卓底包对应的离线二进制，不是依赖泛用GXL猜测。离线地址基准沿用既有kallsyms恢复/指令交叉核对，仍不是Android运行时休眠通过证明。

当前CE DT是20000，实际固件返回-2 INVALID_PARAMS；函数号与Android均native64 CPU_SUSPEND，不优先改SMC位宽。下一候选仅更改state到10000，有直接本机来源；尚未证明固件接受/真正可睡，也不等于WoWLAN能唤醒。

已离线生成独立e900-dtb296-suspend10000，逐路径属性比较确认唯一变化/cpus/idle-states/system-sleep-0/arm,psci-suspend-param：20000→10000，eMMC仍disabled，SDIO/其它属性相同。manifest及Android反汇编已入证据，DTB位于trial-build296/suspend-android-reference，未部署。下一保持当前raw-status内核/其它配置不变，独立DT入口加marker并保留原DT；新boot先核对state/菜单/netconsole，再一轮mem。真实睡眠可能不可恢复，先准备用户物理恢复条件，不能默认下一测试必然成功。

公开TF-A GXL参考（https://coral.googlesource.com/tf-a-mtk/+/035db88ed48463e6c001bfe96671abcb540e0e9e/plat/amlogic/gxl/gxl_pm.c）没有该Android状态约定或已验证suspend实现，不能拿它直接替代本机BL31；本轮不改引导固件。

用户允许后独立state10000 DT已部署并读回，raw-status内核不变，入口备份/storage/e900-build296/suspend-state10000，原DT/eMMC保留不动。执行正常reboot，下一步读运行DT参数与菜单/netconsole，不自动越过观察前置。

## state10000首轮：暂未恢复连接，等待现场反馈

新boot857f68e7-5cde-462e-9e38-b3269bb7f10e，读取运行DT确认10000、raw内核不变，WoWLAN enabled，netconsole READY实收。用户确认菜单正常后一次mem。提交08:28:42.831UTC，systemctl作业提交返回08:28:45.164；netconsole最后可见126.043秒WCN/SDIO/BT设备suspend，之后无日志。Mac首包08:28:52.045UTC，共10无线Magic。发完后11/102 SSH均未恢复，当前未读取到gx原始返回值或PM exit。

相较20000先前-2/0秒并恢复，本次可见现象不同，但不能单靠失联证明state被固件接受或成功睡眠，也不能将netconsole末行当卡死函数（网卡可能已挂起）。等待用户屏幕/灯/遥控恢复反馈，不叠加另一轮。原始结果/前日志已落/storage/e900-build296/suspend-state10000/trial-857f68e7，sender本地归档。当前未断电、未回退。

用户反馈state10000后黑屏、灯全红；短按遥控电源后灯恢复但HDMI仍黑。电脑netconsole随后08:30:57.217UTC收到uptime129.004845 eth0 Link is Up，至少部分内核恢复已执行；11/102 SSH均banner exchange超时（区别于完全不可达），不能只归为HDMI未恢复或成功唤醒。尚未取raw ret，不宣布成功深睡/完整resume，保留现场等待下一恢复动作。

用户已接USB键盘并按Alt+PrintScreen+W，电脑netconsole未出现本轮SysRq/新任务栈，最后仍是129.004845秒eth0 Link Up。不能将历史11月24日Call trace混作本轮，也不能据无输出断言无阻塞任务；USB输入/console输出都可能未恢复。停止本轮，需用户断电恢复后回退state20000及原内核入口。下一追踪重点为PM设备恢复回调，先补分段日志/能够保存证据的采样，再验证；不因红灯/Link Up宣称完整休眠/唤醒通过。

## state10000断电恢复及下一轮证据前置

用户断电上电后新boot5a9de03c-7ff0-4828-992a-0906f8ebe129，SSH恢复。已保存当前dmesg、尝试上一boot journal并检查pstore；pstore空，journal明确未持久化，未找回上轮阻塞栈。远端目录/storage/e900-build296/suspend-state10000/recovery-5a9de03c。三个启动脚本从suspend-log-only-binary中的原始备份恢复，并确认下次选择原Image296和原DT state20000。没有重启；当前内存仍运行raw-status/state10000，不能误报已切回原内核。没有再次休眠。

只读白盒与运行时核对：当前power tracepoints包含device_pm_callback_start/end及suspend_resume；pm_async=1、initcall_debug=N、/sys/power/pm_print_times不存在。drivers/base/power/main.c的dpm_run_callback确实用start/end包围cb(dev)，事件含设备、驱动、父设备、PM阶段和返回值，可区分noirq/early/普通恢复以及配对未返回的设备。不是必须重新编译才有观测。注意这棵树的耗时printk受pm_print_times_enabled控制，不能只写initcall_debug就保证runtime开始打印；缺失pm_print_times节点说明不能假定该入口可用。

下一轮先完成可取回性再触发：启用上述三个窄事件、保存原设置和每CPU丢失计数，按设备及任务/CPU关联start/end；异步恢复下多个未配对start并不能直接指定唯一阻塞者。第一轮保留pm_async=1，避免同时改变恢复顺序；后续若需串行化须列为独立变量。仅内存trace在用户态未解冻/断电时会丢失，netconsole在NIC挂起期间也有缺口，现有trace节点存在不等于证据已闭环。必须先准备内核侧恢复后输出/有界卡住转储或经验证的持久存储方案，再重做state10000。未实际启用trace、未安装新hook、未认定具体驱动。不得单靠最后一条Link Up把故障归于HDMI，也不将本轮记作WOL/WoWLAN通过。

## 0057：默认关闭的内核超时转储（源码就绪，尚未部署）

新增linux/0057-gxlx2-pm-timeout-diagnostics.patch，作用在gx_pm.c已有PM notifier。参数gx_pm.e900_pm_timeout=30（合法10..120秒；默认0关闭；只读参数）且确认为GXLX2时，在PM_SUSPEND_PREPARE安排一个timer；PM_POST_SUSPEND同步取消。超时仅一次ftrace_dump(DUMP_ALL)与show_state_filter(TASK_UNINTERRUPTIBLE)，无panic/自动重启/硬件复位/PSCI参数改变；remove先注销notifier再同步取消，避免回调重新arm。0055的返回行为原样保留，本补丁不解决固件参数错误。

ftrace_dump会停止并消耗全局trace，所以它是显式诊断动作，不能用于日常默认运行。timer从PREPARE起算，慢挂起也可能触发；不是“CPU恢复后30秒”的计时器。IRQ关闭、计时停滞或NIC未恢复时仍可能无输出；没有dump不排除早期挂起。后续恢复正常而没有trace也需先查超时是否消费了trace。不要并行读取trace_pipe。暂不加tp_printk，避免每个事件同步console的额外扰动。

### 下一次执行矩阵（需新内核并先等用户能观察/断电恢复）

1. 先部署包含0057的新内核并保留原内核入口。保持当前已验证的SDIO/显示设置，独立DT只改state10000；启动参数增加gx_pm.e900_pm_timeout=30与no_console_suspend。核对参数节点读回30，原DT/eMMC不动。新构建同时包含0055，与先前raw-status二进制不同，必须明确记录，不能冒充同版本单变量对照。
2. 正常菜单及eth0 netconsole READY实收后，先保存boot/cmdline/运行DT/所有trace设置与旧trace。要求current_tracer=nop、全局没有其它启用事件或事件过滤/trigger/set_event_pid；存在其它采集则停止，不能清空别人的数据。保存每CPU stats与掩码。buffer_size_kb设128（每CPU），只启用power/device_pm_callback_start、device_pm_callback_end、suspend_resume；不启用函数追踪。保留pm_async=1并记录。
3. 在尚未休眠的正常态，通过一次CPU无关的设备runtime活动不能证明system-PM事件有效；必须以事件format存在、enable读回1、trace写入marker及接收器marker作为配置检查，不把它写成恢复路径实测通过。配置确认后停止，等待用户允许这一轮休眠。
4. 一次mem，定时无线Magic沿用既有脚本/记录。若无法连接，先等待超时转储；观察者反馈红灯/黑屏后不叠加试验。若需遥控恢复先等用户响应，保留它与Magic唤醒的因果区别。连续外部日志保存boot分界，最多本轮一次，不自动重试。
5. 对照machine_suspend前后、dpm_resume_noirq/early/resume/complete与thaw阶段，按设备、线程/CPU、阶段关联start/end。异步多项未返回需结合D态栈与父依赖，不把最后一个事件直接认成根因。若trace丢失/溢出或转储未发出，标记证据无效，先补输出机制，不换驱动猜测。
6. 若成功恢复，保存trace、dmesg、每CPU stats、原始netconsole及用户画面；恢复本轮原trace设置和启动入口。若失败断电后只做恢复/保全，不自动复测。除非新证据要求，下一轮才将pm_async=0单独作为序列化变量。

主机check-pm-timeout.py已在固定SHA上实际应用0055+0057并执行真实helper，GNU89/99 -Wall/-Wextra/-Werror通过：默认关闭、其它CPU不arm、10..120边界、未知事件无操作、成功/abort的POST取消以及超时只dump。check-pm-suspend-result.py通过；workflow已加入新测试，installer已纳入0057。尚未ARM编译/部署，未再次休眠；不能宣称取回闭环已实机通过。

## 首次0057构建失败：0056头文件顺序已修

Actions run46245413023（5199a2166e）失败，用户提供具体错误：hdmi_tx_hw.o编译时cpu_version.h的bool未知。确认0056把该头放在linux/types.h之前，供应商头本身未声明bool/u32；这不是已定位的PM运行时故障。现将cpu_version.h移至types.h之后，未改诊断行为。旧函数测试自带stdbool.h，未覆盖真实头文件顺序，故此前主机通过不能代表ARM编译通过。

check-hdmi-resume-reset.py新增固定SHA真实cpu_version.h与源文件实际前缀的编译检查；仅types/module/version使用最小宿主桩，不模拟完整内核头。正确顺序通过，故意重放旧顺序会因unknown type name被拒绝；原guard/默认行为测试与PM timeout测试通过。全ARM编译仍待重跑，不能宣称已消除其它潜在编译错误。不需要因此清空工具链或全量缓存。

## 0056首hunk上下文兼容性修正

用户报告1852f85e51首hunk失败。已在原始固定SHA hdmi_tx_hw.c上用patch(1)本地复现，故不是证实的缓存/前序冲突。手工移动include后保留了五行前文、一行后文的hunk；git apply接受，patch(1)拒绝。改为标准三行前文/三行后文，仍保持types在cpu_version之前。新增实际patch --fuzz=0应用检查，并与git apply结果逐字比较；通过真实头文件正/负编译与原诊断wrapper检查。此次没有验证完整ARM编译；手动全补丁链尝试在其它VDIN补丁处因未复现构建上下文失败，不算全链通过，不据此修改VDIN或清缓存。当前明确通过的是本次修改的0056固定源文件应用和测试。

## 0053编译声明顺序修正

用户提供emmc_partitions.c编译错误：新增e900_emmc_probe_active在原文件后部static is_card_emmc定义前调用，缺少前置声明。现添加匹配的static int is_card_emmc(struct mmc_card *card)声明，不改卡类型判定或只读策略。原测试提前定义mock遮蔽了声明顺序错误，已将mock定义移到真实helper之后，要求生产代码自身提供前置声明。同时通过实际patch --fuzz=0与git apply逐字一致检查；emmc probe、HDMI resume、PM timeout主机检查均通过。全ARM构建仍待验证。

## VDIN配置新增输入驱动询问已显式关闭

用户日志显示oldconfig对AMLOGIC_MEDIA_TVIN_BT656/HDMI_EXT/HDMI/AFE/CSI及AMLOGIC_MEDIA_ADC提示NEW并读到EOF。这是启用VIN/TVIN后暴露的未指定同级选项；单凭这段不能认定最终编译失败。capture配置现显式将上述六项设为not set，保留VDIN/VIUIN及既有builtin依赖，不改默认关闭capture的基线。管理逻辑同时识别原builtin块和更旧module块，允许准确升级/撤销并保持工具链，拒绝非管理修改。check-vdin-capture完整主机检查通过，含前版配置迁移和还原基线；尚未执行ARM oldconfig/编译，不宣称所有未来新增选项均已覆盖。

## build297部署完成，等待用户冷重启（仅Wi-Fi管理）

成功run46262246099，源码d124f216d4，含0053～0057及配置修正。新Image/SYSTEM/uInitrd/原DT从配套USB产物提取；文件SHA与构建元数据匹配。仅本轮试验DT改state10000，原构建DT仍与296原DT同SHA；下一入口设置gx_pm.e900_pm_timeout=30、loglevel7，无raw-status二进制改动。完整296内核/DT/initrd/SYSTEM原位保留；295四件套逐文件备份到/storage/e900-build297/archived295后移出FAT腾空间，未动eMMC/env。三个原入口备份/storage/e900-build297/previous，下次可恢复。新297文件及三个入口已写入，sync并remount ro；FAT剩39919616字节（约38.1MiB）。当前仍旧boot5a9de03c，未重启/休眠，不能报告297运行通过。

用户指定不插网线，只Wi-Fi，且只能配合冷重启不能看屏幕。SSH102在线、eth0 carrier0；电脑原netconsole接收器8859仍监听36:6666，但没有有线就不能假定它可接新日志。已询问用户是否方便安全关机后冷重启，待回复；不自动休眠或要求画面验收。

无线源码只读核对：uwe5631-aml c9621e32的BSP/sdio/sdiohal_main.c挂起路径在WCN_CARD_EXIST时设置MMC_PM_KEEP_POWER；WIFI/cfg80211.c的WOW_SUPPORT路径根据magic_pkt调用sprdwl_set_wowlan(MAGIC_PKT)。因此“Wi-Fi一休眠必断电”不是准确结论；保电、固件收包、SoC唤醒中断和CPU/设备恢复仍是不同验证项。深度休眠不维持CPU上的SSH或普通日志发送。当前Wi-Fi-only条件下0057超时转储若发生在Wi-Fi未恢复时仍可能取不回，断电又会丢失RAM trace；不能把本轮部署写成日志闭环已完成，更不能无证据重复前轮不可恢复的休眠。

## build297软启动网络通过，Kodi因OSD依赖未启动

用户明确授权软重启，已执行sync/systemctl reboot；新boot d89eb754-721f-4e77-bc2c-b845a4486881，版本20261129122949、Image297/SYSTEM297、state10000、gx_pm.e900_pm_timeout=30均读回。Wi-Fi102已恢复，eMMC disabled，PM三事件存在，pm_async1。未休眠或写寄存器。当前HDMI HPD0，Kodi inactive，因为e900-osd-rdma-image.service返回Unexpected AUTO configuration；其原始记录auto1000080/start34e10000/end34e1010f、irq_before0/0；dmesg内核已执行OSD rearm，随后仍有等待超时。没有可见屏幕且用户不在场，不重置显示或将其判为新黑屏根因，后续对照HPD/实际VSYNC再分析。原始boot-check入证据，完整dmesg位于/storage/e900-build297/boot.dmesg。新内核/Wi-Fi启动通过不等于Kodi或画面通过；WOL/WoWLAN未验。

## HPD0无显示器时启动补偿不再阻断Kodi

确认boot297 HPD0、无OSD完成，已有内核rearm且AUTO1000080；不能依据零IRQ判断缺触发。用户授权修复后，e900-osd-rdma-boot.py在原版本/板型/内核/初始化/无解码守卫之后新增明确HPD读取：0时返回skipped-hdmi-disconnected，不读写寄存器或假定IRQ；1保留全部旧补偿保护；缺失/异常值拒绝。测试覆盖HPD0下三种AUTO且禁止任何MMIO/IRQ读取，HPD坏值/缺失拒绝，连接态旧恢复/回滚通过。

新脚本部署/storage/e900-build297/e900-osd-rdma-boot-hpd.py，实机--check返回HPD0/skipped-hdmi-disconnected。持久临时覆盖/storage/.config/system.d/e900-osd-rdma-image.service.d/50-headless-hpd.conf只替换ExecStart，原SYSTEM脚本保留，删除覆盖并daemon-reload即可撤销。已restart OSD服务并start Kodi，尚待服务最终状态；未写寄存器、未重启/休眠，不能证明显示通过。后续构建包含源码修复后移除临时覆盖，避免旧脚本遮盖新版。

实机后续确认：OSD服务active，Kodi active/running，PID5671；无pending jobs。等待来自原aml-wait-for-dispcap.sh：23:01:38无disp_cap，23:02:40超时后Starting Kodi anyway，正常完成启动，并非OSD修复命令失败。尚无HDMI画面验证。此处未修改原等待脚本或启动策略。

## build297一次WoWLAN：包已发送，SSH暂未恢复

用户明确允许失败时断电恢复后，在同boot d89eb754一次mem。前置：WoWLAN magic启用读回、timeout30、pm_async1、全局nop无其它event/PID filter；保存旧trace/设置，128KiB每CPU，仅开启power回调start/end与suspend_resume。远端/storage/e900-build297/wowlan-trial。发包Mac计划15秒后，首包UTC15:05:34.407，共10包至15:05:38.942，无线MAC48:7e:48:12:8e:eb。执行sync后systemctl suspend提交，命令返回不是恢复证明；尚无PM实际进入/退出时间证据，发包与真正睡眠先后仍需日志核对。随后SSH102超时，未获得after trace/dmesg，不能定位到无线唤醒或设备恢复阶段，不能判成功睡眠。没有有线netconsole，0057输出即使发生也暂未取回。只做本轮，停止叠加试验，等待物理恢复；无寄存器写入/第二次休眠。

本轮后续用户观察：发包后LED仍红，随后按遥控电源开机。两次SSH102仍连接超时，ARP incomplete，旧SSH也无echo返回；未证实网络或完整resume正常。不据LED独立判CPU未醒，不归为IR载波问题。gx_pm_syscore_resume从exit_reg读取resume reason，源码常量REMOTE_WAKEUP=2/WIFI_WAKEUP=5；若系统可达应先保存该原因及PM trace，当前不可读。遥控键码/固件唤醒路由值得对照，红外光学波长不是当前优先候选；不改IR键码、固件或寄存器，等待用户LED状态/物理恢复。

断电恢复后boot f121bb60-4e15-4b07-8886-6048d2df9975，Wi-Fi102/SSH恢复、eth0 carrier0；用户仍一绿一红，证明此灯态本身不能判Wi-Fi失效。OSD服务active，47秒时Kodi activating（已有无HDMI约62秒等待），未验证画面。pstore空、previous journal无持久化，未取得上轮timeout dump/恢复trace。原始恢复文件/storage/e900-build297/wowlan-trial/recovery-f121bb60。停止重复休眠，Wi-Fi-only采样未闭环，不将0057已编译/已部署等同取回成功；下一必须解决断电前内核日志输出/保留机制后再测。

## 白盒找到无线唤醒主机开关未启用（与恢复失联分开）

冷启动f121bb60只读检查，Kodi最终active。实际驱动启动日志：wcn config bt wake host；marlin_send_sdio_config_to_cp sdio_config:0x8c7931；GPIO方式sdiohal_irq46/meson GPIO96有在线中断计数。固定无线源码c9621e32的BSP/platform/wcn_boot.c注释与union wcn_sdiohal_config一致定义bit15=wl_wake_host_en、bit8=bt_wake_host_en；提取真实union宿主编译解码0x8c7931得到wifi_wake0/bt_wake1/sdio_irq3/trigger3，避免只凭数值猜位。远端证据/storage/e900-build297/wowlan-whitebox/result.json。

BSP/Makefile的CFG_AML_WIFI_DEVICE_UWE5621分支启用CONFIG_BT_WAKE_HOST_EN，但CONFIG_WL_WAKE_HOST_EN与CONFIG_WCN_PARSE_DTS均注释；WCN_RESUME_POWER_DOWN/KEEPPWR_RESETSDIO也均注释。wcn_boot.c未解析DT模式下仅在WL_WAKE_HOST_EN编译定义时设置WL_WAKE_HOST，因此当前启动实测与源码一致。WIFI层iw接受MAGIC_PKT不能代替此BSP配置；该缺口可解释无线包无可见唤醒，但尚不证明唯一原因或硬件布线可用。

sdiohal_suspend会KEEP_POWER并disable外部irq（或release inband irq）；resume先恢复flag/card可用状态，执行slp_mgr_wakeup（AML强制SDIO时钟包围），再恢复RX irq和各channel power_notify。源码的无限SYNC_ADDR轮询在KEEPPWR_RESETSDIO宏内，该AML分支未启用，不能拿它直接解释本次卡死。普通RX中断有计数不等于可跨深睡唤醒；wifi_dt.c与BSP SDIO文件未找到对该GPIO注册wake IRQ路径，仍需追芯片/BL301固件约定与真实连线。不能直接启用WL宏或翻固件bit来冒充适配完成。

下一分为两项：A核对原安卓/固件是否支持Wi-Fi专用wake线或复用SDIO IRQ，并找到SoC低功耗GPIO路由；B恢复失联需独立取PM回调/栈，遥控变绿不证明所有设备恢复。当前无有线日志，未进行新休眠或改GPIO/固件。下一实验必须先解决日志取回或获得可区分A/B的有效观测，不能重复发包。

## 唤醒路由对照：确认两个层次，未盲开开关

继续核对固定无线源码：sdio_config bit12:11=3意为复用WL_WAKEUP_HOST(esmd3)作为普通RX IRQ，实机配置也是3；bit15=0仍表示未启用Wi-Fi host-wake动作。GPIOX7在线中断计数增长只证明普通RX路由，不证明BL30待机检测。启用WL_WAKE_HOST_EN在AML分支会按wifi_irq_trigger_level生成高/低电平参数并向CP发送AP_SUSPEND/AP_RESUME通知，不能只手写bit15省略协议。

借用Android底包DT wifi.interrupt_pin=<phandle1a 0x61 0>、power_on_pin=<1a 0x55 0>；CE DT为GPIOX7/GPIOX6。GPIO号码不能跨3.14与4.9直接当物理针脚比较：已离线读Android gxl_gpio_name_to_num反汇编确认其全局GPIOX名称转换基址0x59，CE gxl.h GPIOX0为79而IRQ bank X基数89，涉及AO/本地controller编号空间。尚未把Android原DT第二cell0x61精确交叉到物理GPIO，因此只记录原始数值差异，不宣称硬件引脚错。尤其该Android底包为E900V22E借用固件，不是本板原厂匹配证据；当前CE无线在线，禁止据此换GPIO。

公开一级源码参考：Amlogic GXL P241 pwr_ctrl.c（u-boot revision5e15fb1fe70ac2857e056ad5d238ad8e3373fdb5，blob0a3796b3a5c63b09d5a965939dacba49e3fc849e）get_wakeup_source声明遥控/PHY/BT等，未声明Wi-Fi；detect_key对固定IRQ及GPIO作唤醒判断，说明路由属于板级低功耗固件。它不是本机P291固件，不能据此断言本机不支持，也不能套它的引脚。P291源码URL返回404。参考链接：https://nest-open-source.googlesource.com/manifest_repos/u-boot/+/5e15fb1fe70ac2857e056ad5d238ad8e3373fdb5/board/amlogic/gxl_p241_v1/firmware/scp_task/pwr_ctrl.c

本机现有bootloader.PARTITION及早期live-bootloader只读备份可供离线继续分析，但尚未提取验证本机BL301唤醒表。当前不写eMMC/bootloader/环境，不修改WL开关；下一优先提取本机固件唤醒能力/路由，不再拿公开GXL通用配置代替。恢复失联的日志输出仍是独立未解决缺口，在该缺口关闭前不再重复state10000。

## 本机引导备份BL301解包：detect_key未发现Wi-Fi退出路径

早期live-bootloader/mmcblk0-first4m.bin在offset512后与本机安装底包android-base/bootloader.PARTITION全长逐字相同；源SHA及解包产物SHA入evidence/build297/bootloader-offline/manifest.json。注意它是早期实机备份，不是本轮重新读取eMMC/证明当前CPU内存固件相同。使用开源repk/gxlimg固定6d346b43444e139e7311c88b7d35d994c64a1e05，macOS仅补endian/limits兼容头，成功extract并decrypt BL30/BL301；未调用注入/烧录。离线完整产物位于trial-build297/bootloader-offline，未提交二进制。

BL301=8704字节（SHA88be586b…），Cortex-M3 Thumb。基址1000a400由多个literal解析到精确字符串交叉确认；1000aa00初始化函数从literal1000aa58取Thumb指针1000b6c1，存到power ops偏移128，确认detect_key并非仅凭字符串猜函数入口。实际函数1000b6c0..1000b836，全部指令及literal保存detect-key.disasm。返回r0=r6；退出赋值明确可见8/7/2/6（与CE定义CEC/AUTO/REMOTE/POWER一致），另有r6=r5的特殊路径，需要继续确认参数语义。未发现赋5 Wi-Fi或10 Ethernet的专用路径。GPIO分支命中条件后打印bt wakeup x并继续；没有将该分支当成成功BT唤醒。此结论限定该提取函数，尚未追尽BL30其它可能唤醒/替代入口，不能扩大为芯片硬件不支持网络唤醒。

因此当前至少两道缺口：无线BSP不启用WL host-wake；提取BL301的常规detect_key没有Wi-Fi分支。只开无线宏没有足够依据可完成深度唤醒。下一先交叉BL30对power ops的调用和其额外wake源，确定是否需板级BL301修改；不替换其它板型blob，不写eMMC/bootloader。遥控后设备恢复不完整仍是另一个问题，不能因找到wake缺口就宣称解决resume。

工具主仓库：https://github.com/repk/gxlimg 。U-Boot官方文档将BL301描述为板级SCP电压/休眠参数插件，并列出gxlimg：https://docs.u-boot-project.org/en/latest/board/amlogic/pre-generated-fip.html 。本次结论依据本地原始二进制，不用其它板型源码代替。

## 社区BL301源码可借鉴，但不是GXLX2可直接刷的成品

已检索官方wiki/论坛并实际clone CoreELEC/bl301。默认coreelec-bl301分支仅当前G12系列配置；找到并切换amlogic-ng-on-gxl分支，固定62f9f401a3f9f8e6c4db6b396326913204a35a94。本地仓库../community-bl301。含Generic_21与Generic_21_p241_p281配置，未找到Generic_2a、GXLX2、P291专用配置。官方表列GXL0x21，不列0x2a；不能绕过ID检测套用GXL blob。

实际代码board/generic/gxl_generic/firmware/scp_task/gxl_generic_pwr_ctrl.c：IRQ_ETH_PHY命中置ETH_PHY_WAKEUP；外部GPIO WOL受CONFIG_WOL和enable_wol约束。generic_gxl.h中GPIOZ15/IRQ_GPIO1外部WOL宏默认注释；没有GXL函数中的Wi-Fi专用wake判断，仅suspend.h枚举WIFI_WAKEUP不能算实现。故“社区有WOL BL301”为真，“现成支持本机WoWLAN”为未经证实。官方历史论坛对internal LAN限制的描述不是本机已修改PHY的硬件验收结果，本轮不据此改回结论。

兼容性存在具体差异：社区GXL CONFIG_RAM_BASE=1000a000（40KiB），CONFIG_RAM_SIZE=13KiB；本机提取BL301入口为1000a400，BL30镜像确实含该地址literal，并在10002dec加载1000a400传入调用路径。社区blob不能直接覆盖本机入口。社区generic还带自身电压/DVFS/电源GPIO策略，且P241/P281已有特殊DVFS版；移植需保留本机电压/电源/IR/共享内存契约，不是只把0x21换成0x2a。已保存BL30入口候选反汇编，尚未完整追完调度/额外唤醒源。

下一方案优先：以本机BL301为基准核对ABI/共享IRQ槽、真实GPIO及电源策略，借社区IRQ_ETH_PHY判断实现有线唤醒；无线另需WL host-wake协议与固件引脚路由。先做离线结构/反汇编对照，不直接注入Generic21，不写eMMC/BL31/环境；未生成“可刷成品”。两个目标都还需要先定位遥控唤醒后Linux恢复失联，不把网络wake表改好当resume成功。

来源：官方工具支持表https://wiki.coreelec.org/coreelec:bl301 ，官方源码https://github.com/CoreELEC/bl301/tree/62f9f401a3f9f8e6c4db6b396326913204a35a94 ，对应GXL文件https://github.com/CoreELEC/bl301/blob/62f9f401a3f9f8e6c4db6b396326913204a35a94/board/generic/gxl_generic/firmware/scp_task/gxl_generic_pwr_ctrl.c 。未运行inject_bl301；网站对一般GXL的支持不构成本机适配证明。

## 已确认本机固件公开唤醒能力不含网络（离线回调闭环）

追加定位power ops初始化：literal1000aa5c=1000a771，1000aa36把get_wakeup_source回调存到结构偏移12c；detect_key仍在128。真实get_wakeup_source函数1000a770..1000a7b2，明确在response+4写sources，poweroff为d4、suspend为1d4。按匹配suspend.h语义，含REMOTE2/BT4/POWER6/AUTO7，休眠增加CEC8；不含WIFI source bit5或ETH_PHY source bit9（返回原因10，非source bit10）。response+8写gpio_count2；两个记录分别raw input2/AO/IRQ46/falling与raw input97/nonAO/IRQ8/falling。精确字段、有效函数范围和回调字面量存wake-contract.json及反汇编；GPIO索引保持原始值，未跨版本臆断物理引脚。

BL30的共享槽写函数100036f8执行d380[r1]=r0，直接BL/B.W调用点清单有timer1->slot0、IR42->5、AO_GPIO46->7、AO_GPIO47->8、CEC45->6、GPIO8/9/10/11->1/2/3/4；此直接调用清单无PHY23->slot10。但扫描只覆盖直接分支，不能排除间接/内联路径。BL30实际休眠路径10003d4c从BL301请求command6能力（共享d400/d600），收到response后进入10003ca4配置GPIO并根据sources启用IR/CEC等，说明sources缺网络确实参与唤醒设置，不是闲置文档表。共享RAM结束与IRQ基址d380同社区GXL，但入口差400、工作区布局需另对齐。

此时证据已支持：提取的vendor BL30/BL301组合未通过常规能力接口启用网络唤醒，不应继续用默认深睡反复验包。社区实现可用于新增网络能力与IRQ转发的参考；不能把缺一条返回5/10就当唯一根因。下一仍先对齐本机ABI/电源保留策略，再设计独立固件对照，且Linux遥控恢复失联必须独立修复。未生成或部署改版BL30/BL301，未触发新休眠。

## 有线WOL实测及首次有效恢复阻塞栈（2026-11-30）

用户接线并确认可断电后，新boot b0918f5f-222f-43db-9401-1fef102c7f08，100Mbps/full、MAC02:c9:28:d4:bc:8f、Wake-on:g、timeout30；现有netconsole接收器实收本boot标记。保存trace原设置，128KiB/CPU只开启三项power事件、无filter/trigger/PID过滤。sync已完成再安排15秒延迟Magic并执行一次mem；UTC16:00:56.261..16:01:00.804十包有线MAC，SSH未恢复。未将提交返回当恢复。用户按一次遥控后LED绿；UTC16:02:28内核uptime205.640911出现eth0 LinkUp，网络仍不可访问。

超时转储随后实际收到：16:02:57开始（内核234.504198），16:03:14结束，约17.5秒console输出造成SIRQLong告警，不是凭该告警认定原始根因。保留完整本轮netconsole-after-ir.log，与before-ir/sender/status同目录evidence/build297/wired-wol。这次证明0057在有线恢复后可取回trace/任务栈，不再说观测缺失。

trace恢复点：sdio host d0070000.sdio已end0、mmc sdio:8800已end0；kworker4398开始sdiohal sdio:8800:1 bus resume而未见end。该worker D态栈明确schedule_timeout->__down->down->hci_cmd_send_sync+0xd0 [sprdbt_tty]->hci_set_ap_sleep_mode->bt_tx_powerchange->BSP回调->pm_generic_resume->dpm_run_callback->device_resume->async_resume。BSP栈符号swd_dump_arm_reg是已strip模块近邻命名，具体回调身份以trace设备+源码交叉为准，不能据符号名字误判SWD。

systemd-sleep4316 D态在async_synchronize_full->dpm_resume->dpm_resume_end，SSH/Kodi等用户线程仍__refrigerator冻结，因此网络不可用至少不能归为纯网卡/HDMI故障。sdiohal_resume源码会同步调用channel power_notify，BT回调在恢复分支发hci_set_ap_sleep_mode；hci.c的hci_cmd_send_sync写命令后down(&hci_cmd.wait)无超时，只有收到匹配opcode事件才up。这是具体已观察阻塞位置，但尚需核对命令完成为何没返回、RX恢复先后/回包处理，不能把加timeout当作完整蓝牙恢复修复。

当前WOL唤醒仍未通过，遥控已使CPU/部分设备恢复但PM尚未完成；原固件网络wake能力缺口与本次Linux BT阻塞是两件事。已请用户断电10秒上电，不再重复休眠/发包。下一优先修复可观测的BT无限等待并核对RX完成通路，保留超时/返回码诊断，验收需要正常完成POST和用户态解冻；不再优先猜HDMI或替换BL固件。

## 恢复上线及蓝牙命令有界等待修复（源码待构建）

用户done后新boot c2cb110c-12f8-48c3-bb9a-5153ce0ad0e4，SSH有线11恢复、carrier1、Kodi active。未再休眠。沿实际栈核对：BT mtty_recv直接走rx_data_recv/recv_kernel_event，匹配opcode才up命令信号量；不是经由冻结用户态才处理ACK，所以不能把用户态冻结直接当ACK不返回的根因。SDIO resume已经在channel回调前重新启RX irq，不能没有观测就写成“IRQ始终关着”；具体缺ACK原因仍待send/ACK时序验证。

新增wireless/0002-gxlx2-hci-bounded-wait.patch，限GXLX2命令同步路径：single-flight mutex_trylock（并发返回EBUSY），检查transport write完整长度，down_timeout2秒取代已观察无限down；失败记录opcode/errno并隔离同步命令流到模块reload，防迟到ACK被后续命令误认。只重新打开tty不清fault；只读sysfs参数sprdbt_tty/e900_hci_sync_fault可见隔离状态。新增send/write/匹配ACK日志。其它CPU保留旧发送/等待行为，无新的硬件复位或GPIO配置。

边界：transport write内部仍由原驱动管理（含自身资源等待），本修复只界定实测HCI完成等待，不保证所有内部等待有界。原上层hci_set_ap_sleep_mode等void包装会忽略返回，故fault/日志用于明确BT失败，不宣称controller已恢复；下一应验POST_SUSPEND/用户态解冻并追ACK缺失，若fault为1不能算蓝牙通过。当前模块未替换，无实机新休眠。源码fixture增加固定revision的hci.c，workflow加入check-hci-wait；GNU89/99实际sender测试通过：成功、发包失败/短写、超时、隔离、迟到ACK、并发和其它CPU。check-wireless-major通过，仅无线变更保留kernel/toolchain；check-local在同步最新fixture manifest后全通过（首次本机旧manifest曾不匹配0038，不能冒充全ARM问题）。完整ARM模块编译/硬件恢复待验。

下一只需含新无线补丁的image增量构建，缓存可复用现有内核/工具链；不要求再次全量编译内核，不触发云端构建。新构建后保留有线日志做一次遥控resume对照，WOL包本身仍受固件唤醒能力表限制，两个验收分开。

## 本地低成本对照：蓝牙关闭后有线Magic仍未恢复，待遥控

用户要求不等云构建，已明确这次不是验证0002二进制补丁，而是隔离已观察的BT恢复命令链。c2cb110c冷启动同内核297/DT10000。保存服务原状态到/storage/e900-build297/bt-off-resume/before.json，runtime mask并stop bluetooth与sprd_sdio-firmware-aml两服务；初次停止后rfkill仍unblocked，故没有误报关闭成功。随后显式rfkill block bluetooth，读回两个BT项blocked、Wi-Fi未blocked；dmesg确认MARLIN_BLUETOOTH power0且其它模块仍on。没有卸载模块或改二进制（只复制原ko本地作备份）。保持网络/内核/DT/pm_async不变。

配置与前轮相同三项PM trace、128KiB每CPU、netconsole READY接收，sync完成后UTC16:14:10仅一次systemctl suspend。初始请求用户遥控恢复；用户要求先WOL，遂在同轮挂起中发送十个有线MAC Magic，UTC16:15:11.956..16:15:16.487。等待后SSH11超时、无新netconsole，WOL未通过；尚无本轮PM实际退出/用户态状态。此处不能将BT关闭当网络固件已支持。当前等待用户短按遥控，不叠加新休眠；若恢复成功先收trace证明sdiohal resume结束/POST，再恢复原BT服务和rfkill。失败断电后runtime masks消失，但仍应核对rfkill/服务恢复。源码0002完整行为尚待ARM构建，不拿此隔离冒充补丁验收。

## BT关闭实机对照：PM与有线恢复成功，WCN/SDIO仍失败

用户done（遥控电源）后同boot c2cb110c SSH有线11成功。after.dmesg真实返回arm_cpuidle_suspend=0，Suspended for126.192秒；PM device resume complete3309.921ms，POST_SUSPEND取消timer，UTC16:16:22 suspend exit；Kodi active。与上轮BT开启时卡sdiohal callback/全局async wait相比，禁用BT后至少不再阻塞整机用户态恢复。这是隔离验证，不是已加载0002补丁或完整WOL验收；Magic发送后未恢复、遥控后才恢复，WOL仍失败。

同时暴露共同下层错误：sdiohal_resume channel8（Wi-Fi）返回fail，WIFI_CMD_POWER_SAVE的CMD_RSP_TIMEOUT_ERROR引发WCN assert/dump，随后MMC CMD53 desc_timeout与ret-110。恢复后的ip addr只有有线IP，Wi-Fi地址消失。说明BT无期限等待并非唯一无线问题，超时补丁不应被称为无线controller恢复修复；接下来重点在首次SDIO/WCN命令失联、时钟/电源/寄存器restore与RX完成通路，不能只不断加timeout掩盖下层故障。

本轮原始after.trace/after.dmesg已下载并gzip归档，after.json/trace-stats/before.json保存。完成读取后关闭三项事件并恢复原trace_on/printk。首次还原buffer_size_kb直接写旧展示字符串7(expanded1408)被EINVAL拒绝，已改写数值7成功，之后恢复其余设置；不隐瞒清理异常。两个runtime service masks已移除；BT仍rfkill blocked、两个服务inactive，无线芯片处于assert现场，未强行启动BT，避免在故障总线上叠加动作。要回到正常无线/蓝牙基准需另行安全恢复或用户冷启动并核对rfkill；不能声称全部现场已还原。没有第二次休眠/重启/固件写入。

## 收敛到首个命令回包缺失，现有内核窄函数采集已实际试跑

时序更正：524.466742 sdiohal_resume进入，524.469恢复flag/IRQ后调用channel；527.627先Wi-Fi POWER_SAVE响应超时，驱动mdbg_assert_interface主动设置carddump并关闭普通RX，进入direct_read内存转储；533.825的CMD53 desc_timeout在转储之后。因此它不能直接当作最初SDIO故障原因。dumpmem_rx_callback源码是direct_read的输出回调，不证明普通异步RX通路正常，也不证明芯片在超时前已经自主panic。恢复后debugfs ios为50MHz/实际49.8MHz/4bit/3.3V，但这些配置值不证明首条命令到芯片或ACK回来。后续wlan NETDEV watchdog属于故障后的派生错误，不能倒置因果。

无需新构建可用观测：CONFIG_DYNAMIC_FTRACE/FUNCTION_GRAPH_TRACER存在，无KPROBE_EVENTS。已确认十个全局WCN函数可用，静态resume/IRQ helper未完整暴露，故不宣称覆盖所有函数或返回码。新增scripts/e900-wcn-resume-trace.py，独占空闲global trace时仅追slp_mgr_wakeup、TX enqueue/send/PT write、PT read/RX dispatch/enableIRQ、Wi-Fi suspend_resume/cmd_send_recv/rx_rsp_process，配合PM与irq_handler_entry/exit，按实际/proc/interrupts选择MMC24/25及GPIO46。global clock跨CPU关联，512KiB/CPU，保留所有原设置/旧trace、每CPU丢失统计、失败还原和同boot校验；不触发PM、复位或任意MMIO，不输出包内容。函数入口不证明返回成功，仍需对照已有传输错误/ACK匹配日志。

脚本已上传/storage/e900-build297/e900-wcn-resume-trace.py，--check实机通过；首次遇Linux4.9的set_ftrace_pid显示no pid而拒绝，确认空过滤后按精确展示修正。随后实际--arm/--collect一次无休眠采集成功、配置已还原，原数据/storage/e900-build297/wcn-trace-smoke。只能报告配置/取回/还原通过，不报告尚未执行的休眠链观测通过。

下一轮判据：正常无线基准先确认PT write/read/RX response均有活动，再同配置BT关闭一次休眠（保持蓝牙隔离避免已知全局阻塞），遥控恢复后取trace，找到恢复POWER_SAVE之后TX->host传输->IRQ->RX dispatch->rsp process的首个断点。无事件/overrun/未配对不能排除该级，先补相应缺口，不能直接改时钟/GPIO。现机assert态不再测。用户确认方便冷启动，已执行sync/systemctl poweroff，等待物理断电10秒后上电；网线/U盘保留，不宣称已冷启动。runtime BT masks先前已移除，下一boot核对原蓝牙服务与rfkill是否恢复。

## 2026-11-30 冷重启恢复与浅休眠对照计划（未执行）

上轮boot906b1669于UTC02:03:02请求mem，Magic发送02:03:13.450至17.981；未恢复SSH，随后用户冷重启，不能把它当成遥控恢复对照，RAM中的after trace没有保存。发送记录归档wired-wol/sender-906b1669.json。

当前boot66ae9e0d-af31-4fcb-993d-beaeea67fbb8，有线11和无线102在线，Kodi/bluetooth/sprd_sdio-firmware-aml均active，tracer nop；eth0 wakeup enabled、ethtool g、Link yes。未再挂起，未修改bootloader。

新变量：仅将挂起目标从mem换为freeze，作为绕开BL301深睡入口的替代能力验证，不冒充深睡WOL修复。kernel/power/suspend.c的freeze_enter在平台enter前执行；gx_pm的freeze ops仅设置/清除pm_state。meson6-dwmac的SIMPLE_DEV_PM_OPS仍使用同组设备挂起/恢复函数；stmmac_suspend保留PMT及irq_wake，stmmac_interrupt调用pm_wakeup_event。注意该调用在读取IRQ原因之前，故不能仅凭恢复就认定Magic触发。

预定单轮：先保存同boot正常网络/唤醒计数，关闭BT作为已知无限等待的固定隔离条件，配置窄PM/WCN与以太网IRQ观测、netconsole；请求freeze后保留至少10秒不发包窗口，再发一次Magic批次。比较machine_suspend开始/结束、发送时刻、以太网唤醒计数与PM POST/用户态恢复，检查trace丢失。若发包前已退出，则本轮不能证明WOL；若发包后完成恢复且以太网唤醒证据吻合，只能报告浅休眠单次通过。失败不重复，以遥控或冷重启恢复；必须先得到用户方便协助的回复。BT隔离、WCN恢复及更高待机功耗均为边界。当前只完成源码核对/计划，尚未执行freeze或宣称成功。

## freeze单轮：Magic后恢复，深睡WOL仍未通过

用户“执行”授权后同boot66ae9e0d单次echo freeze > /sys/power/state（直接内核接口，非systemctl suspend；未走systemd sleep hooks）。先runtime mask/stop两个BT服务及rfkill block，读回blocked；trace额外加入eth IRQ26。

UTC15:08:47.627262进入PM；machine_suspend[1]从内核2686.406045到2692.841618，实际静默6.436秒。发送器原定20秒后发包，但准备/请求有延迟，未达到计划的10秒静默窗，如实保留，不能声称完全按计划。首Magic为UTC15:08:55.230886，按同轮PM入口UTC/内核单调时间换算，machine_suspend退出约15:08:55.3269，晚于首包约96毫秒；eth IRQ26在2692.892860处理，之前无eth IRQ记录。以太网event_count/active_count由0变1，wakeup_count仍0，不将该字段误读为1。PM返回0，POST完整，suspend exit15:08:56.595967。四CPU trace overrun/dropped均0。

同boot SSH有线恢复、Kodi active、wlan0仍102；没有先前POWER_SAVE超时/WCN assert。恢复过程有一次CMD52 CRC重试及重复debugfs注册错误，不能写成完全无驱动错误。以上支持“BT关闭条件下，浅休眠被Magic唤醒”的单次结果；MAC ISR未筛原因，尚无无包对照/重复验收，不能排除巧合其他唤醒，也不能推广为深睡WOL或蓝牙开启恢复通过。未测HDMI/功耗。

原始trace、stats、前后wakeup、完整dmesg压缩及发送时刻已归档evidence/build297/freeze-wol。trace采集后自动还原nop及filters/clock/buffers；runtime BT masks移除、rfkill unblock、BT与固件服务/Kodi active。未改持久化休眠策略、eMMC或BL。下一有意义验收为freeze无包静默对照+Magic重复（固定BT关闭），再单独验蓝牙开启；失败保留现场，不再重复已知mem默认固件发包。
