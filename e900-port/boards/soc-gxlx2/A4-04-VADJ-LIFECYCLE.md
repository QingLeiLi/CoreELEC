# A4-04：VADJ offset、锁存、提交与恢复

2026-12-09；基准 `e6622af1ed`，有效内核补丁至0067。本批只读审查，没有设备操作、行为补丁或新构建需求。

## 端到端的软件路径

`amcsc:video_process` 依据HDR/HLG返回的请求位设置 `vd1_contrast_offset` / `saturation_offset`，并置 `FLAG_VADJ1_CON` / `FLAG_VADJ1_COLOR`。无对应请求时会清offset（饱和度另有GXTVBB/TXL的SDR转换特例，2a不命中）。

`amvecm_on_vs` 先调用矩阵处理，再在 **VD1且vf非空** 的普通路径调用：

```text
amvecm_bricon_process(brightness, user_contrast + contrast_offset, vf)
amvecm_color_process(user_saturation + saturation_offset, user_hue, vf)
```

`CSC_FLAG_CHECK_OUTPUT` 预检会提前返回，不执行这两个消费者；probe未就绪、Dolby认证以及其它矩阵早退也需分别核对。不能把执行过矩阵预检等同于VADJ请求已消费。

### 真正落到哪些地址

| 项 | 默认选择及写法 | 边界 |
| --- | --- | --- |
| 对比度 | contrast_adj_sel默认0；`vpp_vd_adj1_contrast` 在2a走legacy `VPP_VADJ1_Y=0x1d41` 的低8位，值为 `(cont+1024)>>3` | 亮度高字段保留；与GXL选同址同算法，不走G12的Y_2/UV矩阵辅助路径 |
| 饱和度/色调 | `vpp_vd_adj1_saturation_hue` 生成旋转/增益矩阵，2a写 `MA_MB=1d42`、`MC_MD=1d43`，置 `VPP_VADJ_CTRL=1d40` bit0 | 已通过layout能力选legacy；用户post参数还会叠加到系数，清HDR offset不等于清掉用户设置 |
| 可选RGB对比度 | contrast_adj_sel非0才走 `vpp_vd1_mtx_rgb_contrast` | 本批未把此非默认路线当作默认行为，也未验证运行时切换两种路线时是否完整清理 |

这些是VCBUS索引，寄存器写经VSYNC接口提交；模型只能证明提交意图，不能证明RDMA落地或实际色彩。

## 关层和恢复不能只看软件变量

- `disable_vd1_blend` 本身不清这两个offset；`amvecm_on_vs` 无vf时不消费上述VADJ请求。无帧期间保留旧硬件值不自动构成故障，也不能宣称关层已恢复中性矩阵。
- 如果矩阵预检已经请求中性设置，但消费者尚未运行，offset可以为0、latch仍非0、硬件仍是旧值。下一有效VD1帧消费后才提交恢复。
- 普通有效帧走相同中性设置时，完整模型能恢复至先前相同用户基准，并非只能置位不能清理。**前提是恢复请求确实产生且被有效帧消费**；本批不执行完整CSC状态机，未证明每种早退/播放生命周期必然满足该前提。
- 所查amvecm suspend/resume回调只切probe_ok，不主动重写offset或VADJ矩阵；不能拿它们当完整PM恢复保证，其它模块/寄存器保存恢复仍需A10核对。

## 两个通用风险的准确等级

### 越界对比度会消费请求而不写

`amvecm_bricon_process` 先清CON latch，再调用底层；底层在cont不属于[-1024,1023]时直接返回，无错误上报或自动重试。模型用2048复现了旧寄存器保持、latch清除、下一普通帧不重试。

这是**输入处理合同及潜在丢更新风险**，不是当前默认有效帧故障已经复现。HDR对比度计算会先clip目标值，再用“目标减用户值”生成offset，正常合成应落合法区间；还没证明稳定默认参数能生成该越界值。用户修改基础参数与旧offset混用等交错需另查，暂不更改拒绝/重试语义。

### 色度解包依赖编译语义，不能漏看内核编译参数

实际源码的 `(mab<<22)>>22` 等对有符号int移位，普通C/Clang UBSan在中性矩阵即报告左移不可表示。但**本内核Makefile第893行已通过cc-option加入 `-fno-strict-overflow`**；主机带该选项或-fwrapv复测不报此诊断。

因此普通C的报错不能直接证明当前ARM内核错误，更不能称为黑屏根因。本批主模型使用该内核选项；后续如做可移植无符号解包重构，需单列等价检查及真实ARM编译，不能用它夹带布局更改。记录这种依赖是为了避免以后换编译器/测试harness又误判。

## 检查范围及结果

提取真实offset清理块、锁存消费者、legacy对比度及色度矩阵函数，用模拟寄存器执行GXL/2a、两组用户post基准、八阶段，共32阶段。覆盖中性→合成非零调整→无帧保留→预检产生中性请求→下一帧恢复→稳定帧，以及越界丢请求。

两CPU的本批寄存器写值一致；恢复后回到各自原用户基准；预检时软件中性、latch待处理而硬件旧值的中间状态可复现。非零调整是合成输入，不表示hdr_flag=0x13默认会产生它。

调用者调度和contrast计算为替身；hue仅测0，未执行完整HDR/CSC、非默认RGB对比度、寄存器恢复、真实IRQ/RDMA或画面。旧源码中未使用的局部变量另屏蔽 `unused-but-set-variable` 主机告警，不修改实际函数计算。

证据：[原始源码/哈希](../evidence/a4-04-vadj-lifecycle-20261209/source-evidence.json)、[模型](../evidence/a4-04-vadj-lifecycle-20261209/model.json)、[阶段记录](../evidence/a4-04-vadj-lifecycle-20261209/trace.txt)、[编译选项对照](../evidence/a4-04-vadj-lifecycle-20261209/shift-compiler-contract.json)。复现：`audit-vadj.py /path/to/effective-kernel /tmp/e900-vadj-audit`；普通C sanitizer的预期失败记录不能当成主模型失败。

下一A4-05核VADJ/PQ使能及其它覆盖/恢复写者，确认系数提交之后是否还有关使能或回写旧值。保留上述条件性风险，不新增默认补丁；0067独立实测仍优先。
