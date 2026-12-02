# eMMC CRC：采样相位与PM白盒检查（2026-12-03）

用户要求再查eMMC；本轮只读，无新PM/重启，无改频/相位、存储写入、格式化或fsck。

## 事实

正常当前boot42370926，目标50MHz/实际49.8MHz、4bit SDR/MMC high-speed、3.3V，芯片8GTF4R。sysfs life_time=01/01、pre_eol_info=01；不单凭这些健康字段排除信号/供电/介质故障。

冷启5.548995s CMD18读出现data CRC/-84，驱动NONE_TUNING重试rx_phase0→1，随后启动正常。此前WOL恢复也见CRC，严重时CMD18多轮失败、/storage inode IO错误、Kodi stop阻塞软重启。故不是只能归因PM，也不能说当前已证明物理坏块。

固定实际DT兼容amlogic, meson-mmc-gxl、base d0074000。仅只读CLOCK/DELAY/ADJUST/CFG四配置字（不读清状态寄存器），当前CLOCK01001254：div20/src1/core_phase2/tx_phase0/rx_phase1，tx/rx_delay0；DELAY0/ADJUST0、CFG00804891的bus_width1即4bit，与软件ios一致。定义来自精确固定提交sd.h。GXL legacy控制器由DT明确选择，不是因SoC较大CPU ID误选G12控制器的已证案例。

O_RDONLY|O_DIRECT分别读取/dev/boot、/dev/recovery前8MiB各两次，总32MiB；每个范围两次SHA256相同，CRC计数1→1，无新增错误；每次约0.377～0.379秒。没有读写挂载中的动态data作为一致性参考，也没有写卡。样本不能覆盖全盘，不证明介质完好或相位1跨温度/PM长期稳定。

## 可证源码行为

- meson_mmc_clk_init初始rx_phase0/core_phase2。
- IRQ失败处理NONE_TUNING分支相位0..3循环尝试，同时更新pdata->clkc；没有在此模式做完整读窗口校准。一次0失败1成功是相位方向的证据，不是把1硬编码的充分依据。
- legacy platform suspend调用meson_mmc_shutdown，有hw_reset时拉复位低500ms再高；该platform本身无对应resume。但MMC core卡设备仍有resume回调，因此不能仅看到平台缺resume就断言“整个卡漏初始化”。实测PM平台suspend约500ms、resume约2微秒；卡resume随后执行。
- CONFIG_AMLOGIC_MMC的_mmc_resume：mmc_power_up→mmc_hw_reset(host)→mmc_card_clr_suspended。mmc_hw_reset调用bus reset→mmc_reset→mmc_init_card，所以有完整重新初始化入口。**缺陷：_mmc_resume忽略mmc_hw_reset返回值，失败也清suspended并返回0**。当前未捕获该返回值，不能声称此错误传播缺陷就是CRC根因。
- GXL set_ios包含频率/宽度/timing，SDR模式不会主动重新选择RX窗口。无证据允许盲重放整片寄存器或持久写死相位。

## 下一实验：不把修复错误报告冒充修CRC

1. 观测应覆盖正常参考→挂起前→恢复卡初始化前/后→首个CRC：CLOCK/DELAY/ADJUST/CFG、host->ios、缓存pdata->clkc/bus_width、命令/返回码、实际mmc_hw_reset/mmc_init_card返回值；日志仅PM边界或首错，驻留/远程导出，不依赖出错eMMC落盘。类型/值来自同提交，不新增任意地址接口。
2. 先用只读稳定区域证明基准，再对照只改变50MHz→25MHz（相位/总线/镜像其它项不同时改）。运行时debugfs时钟路径应先核对其持锁与set_ios实现，当前本轮未试写；若选择DT单次启动路径，先有救援和现场恢复条件。测试正常读取、冷启动首错与恢复首错分开，不用正常态重复读无错宣称PM已修。
3. 若25MHz明显消除错误，继续确定时序窗口/相位初始化策略，不能直接宣称芯片磨损；若仍失败，对照实际配置/复位结果、数据线错误状态和已知正常Android时序，避免连续写挂载根盘。
4. 返回值传播缺陷可独立修复，限定目标为不伪报恢复成功；须保留失败态/errno并做实际C测试，不能把“报错更准”当读写可用。

当前仅收敛线索并准备观测/单变量判据；没有新增存储补丁、未修改已工作的内部引导/DT/BL/ENV、未再次触发CRC实验。无线IRQ修复是另一条已选入构建的变更，不用它替代eMMC验收。

## 后续落实：错误传播/边界快照已入源码，稳定态临时降频完成

Linux0060已加入decoder installer/CI：GXLX2卡resume检查mmc_hw_reset实际errno，失败保持suspended、不误标runtime active，pm_runtime_enable清理仍执行；其它Amlogic家族原返回政策保留。复位前已power_up的legacy controller、复位成功后各读一次CLOCK/DELAY/ADJUST/CFG、软件ios与cached clock/width；失败后不盲读寄存器。另在现有首次错误设置重试前，仅GXLX2 eMMC记录同一组配置及命令/参数/status；不在每次重试或正常请求打印，不新增任意地址接口。snapshot反映配置而非有效数据，不以日志存在代替ARM或硬件验收。

check-emmc-resume.py对实际补丁后的_mmc_resume/mmc_resume/配置函数做GNU89/99、CONFIG_AMLOGIC_MMC开关、GXLX2/其它家族、成功/失败、已挂起/未挂起、runtime延迟resume与controller版本矩阵。验证失败状态保留/errno、锁配对、runtime标记、仅powered有效legacy对象快照，首次错误在调相前；全60补丁顺序/installer与缓存逻辑通过。显式补linux/io.h后重测通过。ARM与实际新代码尚未编译部署；0060是错误处理与观测，不是已修CRC。

标准debugfs clock实现已核对：范围f_min..f_max检查，mmc_claim_host→mmc_set_clock→release，走正常set_ios；故无需直接写CLOCK硬件。实际同boot通过该入口50→25→50MHz，未换phase/宽度/镜像/其它变量，无新睡眠/重启。50MHz目标实际49.8MHz、25MHz实际24.9MHz；每档boot/recovery前8MiB各读两遍、每档32MiB，总64MiB O_DIRECT，跨档/重复SHA256均一致、各档新增CRC/CMD18为0。50档约21.2MiB/s，25档约11.0MiB/s；仅下降频率会近似损失一半顺序吞吐。

重要限制：两档均从已稳定RXphase1开始，故未重现phase0启动错误或PM恶化，**不能从两档无错证明25MHz修复**；本轮无理由把降频永久设为默认。已恢复clock50000000/actual49800000，Kodi/sshd active，BTfaultN，本bootCRC仍只原启动一条。未持久改DT/引导/频率，读取范围固定、没有块写；系统自身后台写入不属于本试验数据写入。

下一需要新decoder+image（0060触及内核；已并入无线0005），在可恢复前置下仅一轮PM取首错配置/复位返回及无线ACK。若新日志证明参数丢失，按明确字段/阶段修；若参数一致但CRC仍在，再以正常首启与PM故障的实际读窗口对照推进。禁止把本次稳定态读测当成PM已修，或继续无观测地反复挂起。
