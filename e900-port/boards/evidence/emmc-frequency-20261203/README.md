# eMMC SDR频率余量：50/25/50对照及板级保守策略

2026-12-03。用户“先查emmc吧，一起构建”。同boot84d46e6f、f718/run47032240374、4-bit/3.3V/MMC HS。没有重启/挂起、修改BL/ENV/板DTB或直接写MMIO/块设备。切频只走标准debugfs clock→mmc_claim_host/mmc_set_clock→set_ios。已知稳定raw boot32MiB作为固定只读数据，普通文件测试仅1MiB，临时文件已删。

## 最早错误已经能按数据线解释

固定内核sd.h的sd_emmc_status定义rxd_err[7:0]为各线接收CRC、多个块OR汇总；vstat0xe1ff0004低8位=04，指DAT2。最初四次及本轮三次错误均该值，不是响应CRC/写CRC/描述符错误。IRQ路径把rxd_err映射HOST_DAT_CRC_ERR=4/-EILSEQ；失败请求触发NONE_TUNING的四相位轮转，更新cached/live CLOCK。本轮缓存与实际配置无失配，未发现G12控制器误选证据。

不能从单线CRC直接判物理线损坏：当前能确认传输余量/频率相关，尚未区分走线、pull/drive、供电、采样边沿及器件原因。Android参考DT同为50MHz/tx0，CE继承pull-up及DS pull-down，尚未发现足以据此改pinmux的源码缺陷；不盲写GPIO/时序。

## 同源只读A/B/A

开始时50MHz/rx0/总CRC4，预定最大128MiB、错误预算8，任何摘要错/IO错误/配置除分频外变化即停止并恢复原时钟。

| 阶段 | 实际时钟 | 读取 | RX相位前→后 | 新CRC | 耗时 |
| --- | --- | --- | --- | --- | --- |
| A参考50MHz | 49.8MHz | 32MiB | 0→1 | 1 | 1.525s |
| B 25MHz第1次 | 24.9MHz | 32MiB | 1→1 | 0 | 2.919s |
| B 25MHz第2次 | 24.9MHz | 32MiB | 1→1 | 0 | 2.919s |
| A恢复50MHz | 49.8MHz | 32MiB | 1→3 | 2 | 1.524s |

每次SHA256均5ff508e115fbd4594034cc30739142d2a7e9e6c493c8b5ea61977d327e777eec，匹配部署raw boot。变频前后CLOCK仅divider位变化，RX/TX/core phase、delay、adjust、CFG保持；B与恢复A都从rx1开始，补足历史“只有稳定phase1/两档都无错”的无效区分。50MHz最终数据正确仍不能当可靠性通过。

首次实验finally恢复50MHz，总CRC4→7；没有恢复原RX相位，它是既有失败重试所改，不能宣称控制器全部还原。随后独立验证25MHz：在rx3再读32MiB一致、无新CRC；1MiB普通文件write+fsync+O_DIRECT回读一致，删除并fsync父目录；总错误仍7、IO/响应CRC0。当前**临时保持25MHz/实际24.9MHz、rx3**，Kodi/ConnMan/BT active，错误无增长。旧存储DTB仍50MHz，下次启动旧镜像会重新按旧配置初始化，不能当25MHz持久引导已验。

## 方案及代价

采用本板4-bit SDR最高25MHz作为有证据支持的保守缓解。32MiB顺序读约21→11MiB/s，吞吐接近减半；优先消除本轮可复现的CRC重试，不承诺芯片/电气根因已修，也未证明所有负载或长期可靠。没有启用DDR/HS200/HS400、写死RX相位或修改其它板。

唯一维护值位于boards/gxlx2_p291_1g_e900v21c.dts的E900_EMMC_MAX_HZ，同一宏用于generic parent max-frequency和vendor child f_max。USB默认仍禁内部eMMC，保持原外置行为；后续内部/AML显式转换才启用。make-emmc-probe-dtb.py从本轮编译DTB读取相等cap，全部raw-ro/mpt-ro/mpt-rw派生继承25MHz；AML构建器本来调用同helper，无另一个默认值。父子不同或未知策略拒绝，不取min掩盖漏改。

为不破坏旧已归档685/救援研究输入，精确旧200/100MHz继承对仍沿用原转换器50MHz，metadata明确legacy-inherited-board-50MHz-converter。**用新提交构建的新产物才带25MHz策略；重拿旧685再打包不会自动变25**。生产当前源DTB校验必须25/25，旧例外不参与新源码校验。

## 预检及构建

check-board-preflight.py从真实维护DTS/固定include重新预处理、编DTB并校验；实际三种内部派生频率均25、其它节点逐项相等；故意只把vendor child写回50的真实DTB同时被最终validator/转换器拒绝。PSCI20000负例保留，旧归档兼容分支另测。这里本机无dtc，用本机cpp+设备现有dtc编译；不伪称ARM内核已重编。

源/镜像/缓存检查见host-checks.json。DTS变化按既有缓存规则使Linux及media模块重新构建，工具链兼容键和其它无关缓存保留；未清工具链。构建新commit的decoder+image，包含前轮原生IR及双网ARP源码修复。不触发远端构建或自行推送。

下一版配套部署时必须用新helper启用内部DTB，读回parent/vendor频率25/25及实际ios25MHz；保留旧组。先验新镜像正常首启/菜单、固定数据直读、普通文件同步回读及错误增量，再验断电冷启动rx0和休眠恢复。用户可协助恢复前不做新PM。冷启动/PM/写入长稳、同型第二机及完整Windows AML线刷仍待，不能用本轮热态96MiB读取+1MiB文件代替。

## 用户质疑降频后的根因复核与构建建议更新

**根因尚未找到，f9c2321a74是限速候选，不是恢复50MHz性能的根修。先暂缓以其作最终方案构建；当前临时25MHz保留用于避免已复现的CRC。** 用户明确不接受只靠降速收尾，下一调查须以恢复原频率的可靠性为目标。

追加只读白盒/实机核对：BOOT0..7（包括DAT2/BOOT2）均归d0074000.emmc、mux emmc_nand_d07；输入/上拉配置一致，DS下拉；NAND节点disabled，没有观察到其它消费者抢DAT2或单线反向pull。没有因此修改pinmux。卡HS_TIMING=1、DEVICE_TYPE=0x57、EXT_CSD_REV=8，宣告支持52MHz级模式，50MHz不属于超过所宣告规格的频率；健康字段01不是硬件完好证明。POWER_CLASS=0，对应52/26MHz功率表值均0，源码有正常选择调用，未发现足以认定漏设功率等级的证据。原始BUS_WIDTH读字节不作为卡/主机失配证据。

当前确定的最小范围是卡到控制器的DAT2接收/采样链路，不能再说文件系统或镜像损坏导致这项硬件CRC；但实际采样偏差、pad/驱动/信号、供电/器件仍未区分。现有4个粗RX相位的失败重试不是逐线采样窗口校准。下一需要在mmc host正常持锁/供电/SDR状态下提供可回退、仅DAT2固定延迟字段的受控测量，使用固定已知数据、逐项记录其余配置和CRC/摘要；不能在挂载根盘并发IO时直接devmem写延迟，不能先写死某个“看起来可用”的值。

开机耗时单独对齐：记录中的87.733秒软件GUI交换包含**未接HDMI**的61.46秒disp_cap等待，不代表用户接电视时的启动时间；新25MHz镜像尚未启动，不能将已有开机慢归因它或用无HDMI数据解释所有慢启动。后续接HDMI后重新按既有分段计时采集，避免降频/显示等待混成一个结论。

### 原厂二进制证据带来的优先级更新

后续已从用户原机“旧”备份的真实DTB、启动日志及kernel反汇编确认MMC针对0x2a显式V3布局；当前GXL旧绑定不匹配。见[原厂复核](../factory-mmc-20261203/README.md)。因此本页先前“未发现G12误选/旧controller数据配置一致”不能证明版型正确；尤其always_on/rx_delay按旧V2解释会掩盖物理字段不同。暂停先做DAT2延迟窗口的建议，下一先修正eMMC专用V3描述和初始化、以50MHz/4-bit SDR对照，再评估8-bit DDR。当前限速只维持运行，不作为根修。
