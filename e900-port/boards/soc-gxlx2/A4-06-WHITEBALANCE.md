# A4-06：白平衡、共享矩阵和恢复范围

2026-12-09；基准 `4788e70d85`，有效内核补丁至0067。本批源码/归档DT/主机模型；没有访问设备、启用候选或触发构建。

## 先确认本板默认路线

归档run47465732933 DTB的 `/amlvecm`：wb_en=0、gamma_en=0，wb_sel缺省。`video_rgb_ogo_xvy_mtx` 静态默认0；DT解析先处理这些属性，再调用 `amvecm_wb_init(wb_en)`，顺序没有倒置。

所以在该归档DT、无额外模块参数覆盖的默认合同下：**白平衡关闭，选独立GAINOFF块，而非共享XVYCC矩阵**。这不是今天设备的实值采样；运行时参数/PQ ioctl可以改变它。

| 路线 | 关键寄存器 | 源码行为 |
| --- | --- | --- |
| 独立增益（route=0） | GAINOFF_CTRL0..4=`1d6a..1d6e`；CTRL0.bit31使能，R/G/B gain各11位 | GXLX2与GXL走同一11位offset分支；13位offset只给精确TXLX/TXHD/TM2，不是按>=G12A选择 |
| 矩阵白平衡（route=1，legacy） | MATRIX_CTRL=`1d5f` bit6为XVY矩阵使能，[10:8]为bank选择；共享系数窗口 | `vpp_set_rgb_ogo`按gain/offset生成矩阵并写入。与CSC的XVY矩阵控制/缓存共用字段 |
| 矩阵白平衡（G12 layout） | POST_MATRIX专用寄存器 | 由公共layout能力进入独立路径；2a已被排除，不能将这里当漏切legacy |

地址均为VCBUS索引，字段合同来自实际驱动及其它矩阵写者；本批不替代GXLX2规格书或像素验收。

## 明确的可选路径缺陷：bank选择没有覆盖完整字段

legacy矩阵白平衡中 `vpp_set_rgb_ogo` 写 `MATRIX_CTRL,3,8,2`；初始化 `amvecm_wb_init` 和其它矩阵写者使用的是3位选择字段。只写2位会保留bit10：起始selector为4..7时，要求3后实际变成7，不是3。

这是**指定初态下可复现的软件选择器缺陷**。不能直接声称本板普通播放一定经历该初态：默认route=0；route=1初始化本身也会正确写3位，尚未证明本板随后有写者把bit10置1再调用白平衡。尤其不能把“其它型号OSD可选bank4”推导成本板默认OSD一定这样做。

[candidate.diff](../evidence/a4-06-whitebalance-20261209/candidate.diff)只将该长度2改为3，位于证据目录，**未进入默认补丁集**。4608组实际原/候选函数对照中，432组差异只在这个条件下的bit10；非CTRL的完整寄存器写序列逐项memcmp一致，G12及独立增益路线不变。候选可对有效源码dry-run应用，未ARM构建或实测。

## 开关不等于加载中性系数

`amvecm_wb_enable` 只改软件wb_en和所选硬件使能位，不复制 `video_rgb_ogo.en`，也不加载其默认gain=1024。`amvecm_wb_init(false)` 同样只关所选块，保留其它字段。即使增益路线调用init(true)，也只写CTRL0/1，CTRL2..4的旧offset没有在该函数里清零；初始化不能一概当作全部gain/offset已重置。

模型从全零GAINOFF起步：init(false)→0；enable(1)→80000000（gain仍0）；实际提交en=1、三通道gain=1024参数后才为84000400；disable后为04000400（系数保留）。因此“开白平衡”不能当作“已提交单位增益”。这是一项**系数初态依赖**；未证明当前硬件增益原来为0，更未执行会改变画面的开关试验。

RGB_OGO ioctl受wb_en检查，参数更新另置FLAG_RGB_OGO；硬件/软件gamma路线由video_rgb_ogo_mode_sw选择。后续参数提交还可用参数自身p->en改变硬件使能，与单独wb_en存在不同状态来源。恢复应核参数、使能和系数，不能只读一个bool。

## 共享矩阵的覆盖与恢复

`amvecm_wb_enable(route=1)` 直接改MATRIX_CTRL.bit6；CSC的 `vpp_set_mtx_en_read/write` 则在mtx_en_mux缓存中集中保存/回写多个矩阵使能，包含同一个bit6。

实际函数的受控交错：先缓存bit6=0，再直接enable白平衡→bit6=1，最后按旧缓存提交→bit6又为0。它说明**旧缓存可以覆盖直接写**，不是已经测到实机竞态；若实际调用被序列化、重新读取或RDMA队列顺序不同，就可能不发生。要决定修复必须先锁定真实调用/队列时间线，不加盲目逐帧强制使能。

所查probe/开关并不保存任意旧硬件快照；Dolby/PQ恢复按软件配置重应用（A4-05）。shutdown会显式禁用白平衡，resume回调本身没有完整重载此处系数。整个PM/其它驱动保存恢复仍归A10，不在本批宣称已闭环。

## 检查和下一步

模型使用实际白平衡参数结构、系数常量、完整vpp_set_rgb_ogo、初始化/开关及矩阵使能缓存函数；覆盖GXL/GXLX2/TXLX/G12A、两路线、八种selector初态、使能/参数/矩阵类型/LCD组合。寄存器为替身，没有模拟真实bank内部存储、RDMA、并发调度或像素；本批摘要相同不等于硬件画面正确。

证据：[归档DT](../evidence/a4-06-whitebalance-20261209/dt-state.json)、[有效源码](../evidence/a4-06-whitebalance-20261209/source-evidence.json)、[模型说明](../evidence/a4-06-whitebalance-20261209/model.json)、[原始记录](../evidence/a4-06-whitebalance-20261209/trace.txt.gz)。复现：`audit-wb.py /path/to/effective-kernel /tmp/e900-wb-audit`。

保留本批bank候选及A4-05 PQ候选，均未安装。没有证据将当前默认黑屏归因于这些可选路径。下一A4-07审矩阵/LUT缓存与恢复提交的实际生效条件，避免把软件缓存、直接MMIO、VSYNC队列混为同一时刻；0067仍先独立实测。
