# A3-01：SR 初始化、提交和关闭的能力边界

2026-12-09，基准 `8ee630a417`；固定内核加项目补丁至0067。只读白盒；未改源码行为、访问设备或触发构建。本批不是全部 SR/PPS 审计完成。

## 先分清两类寄存器

| 类别 | 源码地址和访问方式 | 本批结论 |
| --- | --- | --- |
| VPP SR 总控 | VCBUS `VPP_SRSHARP0_CTRL=0x1d91`、`VPP_SRSHARP1_CTRL=0x1d92` | 关层和初始化存在清零写入；不能按名称把它们等同于 SR 内部窗口，也不能因软件 SR mask=0 就推断清总控必然非法 |
| SR 内部窗口 | video 头中 SR0 HVSIZE=`0x3200`、SR2_CTRL=`0x3257`；SR1=`0x3280`/`0x32d7`。amvecm 头中同名 HVSIZE=`0x3e00`/`0x3f00`，通过 offset helper 映射 | GXLX2 的 amvecm SR0/SR1 偏移分别 -0xc00/-0xc80，映射后的 HVSIZE 同为0x3200/0x3280；不能混用两套头文件的裸数值 |
| SR SYNC | `sr_info.sr0_sharp_sync_ctrl` / `sr1_sharp_sync_ctrl` 从初始化和设备数据确定，不能直接套 HVSIZE 的偏移规则 | 0021 已对 GXLX2 的 SR0 sync 访问使用能力位保护；不要把其它窗口的偏移合同套到该地址 |

以上来自固定源码定义和调用，不是 GXLX2 手册对物理存在性的确认。`sr_support=0` 是当前驱动策略，不独立证明硅片里完全不存在 SR IP。

## 正常生命周期核对

| 阶段/入口 | 实际条件 | GXLX2 默认结果与边界 |
| --- | --- | --- |
| `video_early_init` → `vpp_sr_init` | 本板 `/meson-amvideom` 选通用 amvideo，sr0/1_support均0xff；自动策略按精确芯片身份选 mask | raw2a 不命中已列SR型号，sr_support清零；core_support枚举初始0不能当“物理core0存在” |
| `video_hw_init` → deferred `gxlx2_video_hw_apply` | GXLX2默认延迟完成；opt-out保留旧入口 | 两入口都清0x1d91/0x1d92；SR0 SYNC另受mask保护（0021），不是所有SR相关名字一律禁写 |
| probe → `init_pq_setting` → `sr_init_config` | init的TV入口精确列出GXTVBB/TXL/TXLX/TXHD/TL1/TM2；另一入口精确列G12A/G12B/SM1 | **2a两组均不命中，return早于SR表及底部寄存器写入**。不能因2a数值大就断言G12 SR初始化发生 |
| `sr_init_config` 两个调用点 | G12精确名单，或上述TV入口之后的>=TL1 | 默认GXLX2不可达。A2-03核内置表内容不代表这些表本板开机实际提交 |
| `amve_sharpness_init` / adaptive | 调用者都要求精确 `is_meson_gxlx_cpu()` | GXLX与GXLX2是不同身份；2a不走该自动SR1表配置 |
| 播放 `vd1_scaler_setting` → `vpp_set_super_scaler_regs` | 0030对每核内部读写和总控刷新使用真实sr_support，不以super_scaler开关代替物理mask | 默认mask0跳过SR专用访问；公共VE和输出尺寸继续写。super_scaler=0时，已有能力的核仍能被关闭 |
| Dolby播放附加关闭 | Dolby on + STB + 两核enable均0 | 只向0x1d91/0x1d92写0。Dolby可达性另见A2-03，不把此分支算普通播放必经 |
| `disable_vd1_blend` | 非TXL且非TXLX时，关视频顺带清SR | 2a写0x1d91/0x1d92，没有访问SR内部尺寸/SYNC；与默认初始化的总控清零一致。**未发现仅凭此差异必须补能力保护的证据** |
| `amvecm_dejaggy_patch` → `pd_combing_fix_patch` | 后者仅允许TL1/TXLX/TM2/TXL/TXHD | 2a不执行SR dejaggy表写；不能按1080i调用过外层就认定内部寄存器被写 |

`init_pq_setting` 在2a早退前的三个调用已另读源码：`init_pq_control`复制配置；`ai_detect_scene_init`登记回调；`adaptive_param_init`设置指针/软件参数。未在这三个初始化函数中发现SR MMIO。主机模型对它们只记录调用，不以stub执行替代该白盒结论。

## 调试和可选运行路径仍须单列

- `amvecm` 的 `sr peaking_*` 等显式调试命令可调用 `amvecm_sharpness_enable`，后者会写SR内部寄存器，入口没有同视频sr_support的检查。它是**可绕过保护的调试入口**；尚未证明本机默认播放会触发，不能认定当前黑屏根因。外部PQ表同理。
- AI peaking回调的 `enable=0` 分支也有SR寄存器恢复写，关闭功能不一定表示不写硬件。但找到它的帧调用者 `vf_pq_process` 后，实际代码被 `#ifdef BUILD_ERR` 包围，未定义时编译的是空函数。有效源码/项目构建配置扫描未找到该宏的定义；本批没有重取云端逐文件编译命令，因此限定为**默认未定义合同下不可达**。未来若启用该宏或更换AI实现，需重审；不能把回调定义存在直接当成本板每帧执行。
- 本批未覆盖所有手工SR/DNLP接口、外部模块注册/用户态表，以及挂起/恢复的全链路；它们不能被上述默认初始化结果一并排除。

## 可复现检查与结论

从有效源码提取完整 `init_pq_setting` 和 `disable_vd1_blend` 内实际SR关闭块，C99/-Wall/-Werror编译并在128个CPU ID × 两种LCD选择 × 初始化/关闭两阶段运行，共512个阶段记录。检查2a初始化只有三个软件调用、与GXL同值；关闭仅1d91/1d92清零；TXL/TXLX跳过此关闭块。

这是**直接函数/块行为模型**，被调函数和MMIO均替身；不是完整内核执行、RDMA落地或硬件安全访问证明。不据此宣称修复黑屏。

证据：[source-evidence.json](../evidence/a3-01-sr-lifecycle-20261209/source-evidence.json)、[model.json](../evidence/a3-01-sr-lifecycle-20261209/model.json)、[原始阶段记录](../evidence/a3-01-sr-lifecycle-20261209/trace.txt.gz)。重跑：

```sh
python3 audit-lifecycle.py /path/to/effective-kernel /tmp/e900-sr-audit
```

本批未新增行为补丁/构建需求。下一A3-02核PPS `last_line_fix`、格式器及相位的剩余数值判断，追到实际写值；调试接口保护作为独立加固待办保留。A1/0067仍是新构建首先验收项，不更换优先级。
