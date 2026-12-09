# CPU 代际判断审计：第一阶段（2026-12-05）

**12月9日第二阶段**：[剩余分支、DT绑定与优先级](soc-gxlx2/LEGACY-BRANCH-FOLLOWUP-20261209.md)。已刷新全量清单，确认4个DI原始判断与GXL同值、di_multi无本板DT匹配、OSD取GXL设备数据；新列VPP公共输出尺寸/路径、SR关层能力覆盖、背景色位宽三组候选。本轮无行为修改，先验0067，不混装新VPP实验。

详细资料已归入[SoC兼容性档案](soc-gxlx2/README.md)；构建期间的只读白盒结果见[VPP/MIF/PPS记录](soc-gxlx2/VPP-MIF-PPS-NOTES.md)。本轮未增加固件行为修改。

## 已完成与范围

新增0066，把已建立的55处VPP/CSC G12A边界例外收拢至公共头 `include/linux/amlogic/media/utils/meson_compat.h` 的 `meson_vpp_has_g12a_layout()`。这是等价重构，不再复制 `>=G12A && !GXLX2`。DI的能力等级也由此公共头提供 `meson_di_capability_id(legacy_gxlx2)`；真实SoC身份不变。

**另修复两处DI下游遗漏**：video_hw.c消费DI post输出时，原来按真实CPU ID写DI_IF2_GEN_REG3和DI_IF0_GEN_REG3，可能与0065选中的legacy DI不一致。现在查询导出的 `di_get_capability_id()`，与DI内部及boot-only opt-out同源。DI_IF1写入保留；其它CPU和关闭修复时保持原行为。ARM链接/modpost及实机隔行播放未验，不能宣布IPTV黑屏已解决。

全量扫描核验固定内核归档43,830个常规C/头文件的Git blob，以及外置媒体模块完整203文件；五个头文件符号链接不是独立源码，未计入。扫描后应用全部E900内核/媒体补丁（含可选诊断），得200个文件、3116处关键词命中，其中1012行为数值排序候选。**这些不是3116个调用点或1012个bug**：包含宏定义、表项、多行表达式、不可达/未绑定驱动；本阶段完成了枚举与重点分流，没有逐处完成语义审计。

[完整清单（gzip JSON）](evidence/cpu-dispatch-audit-20261205/inventory.json.gz)保留package/path/有效源码行号/上下文、覆盖范围和补丁SHA256；[逐文件统计](evidence/cpu-dispatch-audit-20261205/FILES.md)。稀疏检出只包含部分文件，本轮未将它当完整源码。固定版本见pins.json。

## 为什么不能统一伪造CPU ID

| 范围 | 当前应使用的出处 | 状态 |
|---|---|---|
| 真正SoC身份、固件/SMC接口 | 原始get_cpu_type/get_cpu_major_id | 必须保持GXLX2；内核与外置媒体模块各有一套接口 |
| DI寄存器与video侧DI写者 | 公共DI能力函数；video通过di_get_capability_id查询 | 0065+0066同源，保留di.e900_di_legacy=0回退；硬件待验 |
| VPP/CSC的已知G12A寄存器边界 | meson_vpp_has_g12a_layout | 55处现有例外等价收拢；不代表所有VPP能力已建模 |
| OSD | DT匹配的osd_device_data，而非一律读取真实CPU ID | osd_gxl数据.cpu_id=GXL；须结合具体DT匹配，不把所有OSD数值判断当误分支 |
| HDMI | 既有逻辑chip_type与GXLX2独立寄存器访问/PHY适配 | 已有适配同时涉及旧逻辑与独立访问方式，不能被DI/VPP函数覆盖 |
| 解码、共享时钟、DDR/PHY/MMC | 各自能力/设备表及原始身份 | 不能按目录名或CPU大小统一退GXL；保留现有已验证配置，下一阶段分别审计 |

公共头明确限制适用范围：禁止拿这两个能力函数选择HDMI访问方式、解码微码、时钟表、PHY、MMC、GPU和SMC。集中入口解决已建模能力的重复判断；发现新硬件差异时需要新能力定义，不存在安全的全局“一键legacy”。

## 尚未修、需要继续白盒的具体入口

| 优先级 | 入口 | 源码已证实的行为 | 尚缺什么 |
|---|---|---|---|
| 下一阶段 | video_hw.c两处last_line_fix | >=G12B将标志设true，随后写入VPP_SC_MISC/VD2_SC_MISC的VPP_PPS_LAST_LINE_FIX | GXLX2该位的实际能力/触发条件与对照，不能仅凭2a较大判定必须清除 |
| 已找回历史阴性 | video_hw.c VD1/VD2格式器 | TXLX或>=G12A时写fmt_ctrl bit29；191–194单独跳过仍黑 | 不再安排重复试验；新隔行场景若有证据再重开，位名未独立确认 |
| 已追到默认有效写者 | video_hw.c dummy data初始化 | 默认GXLX2绕过原函数主体，延迟完成函数step4直接写0x4080200 | 如需修正必须审计有效写者/模式/后续写者；本轮不改数值 |
| 后续独立阶段 | 外置h264_multi/vmh264.c | >=G12A额外写VDEC_ASSIST_CANVAS_BLK32，多处buffer配置 | 确认GXLX2解码块是否具备该能力与所用微码；已有H264成功不足以证明每个分支正确，也不支持盲删 |
| 后续独立阶段 | h265/vh265.c、vp9/vvp9.c、vdec.c | 大量基于独立AM_MESON ID的寄存器/缓冲/固件选择 | 按已支持格式分组审计，不直接复用VPP的legacy函数 |
| 待核查绑定 | di_multi / di_local | 顶层Makefile使用与legacy DI相同的CONFIG_AMLOGIC_MEDIA_DEINTERLACE | 不能因配置中无单独DI_MULTI=y就断言不编译；需核对后续CoreELEC补丁、注册/绑定与实际provider |
| 已做分流 | vlock.c的TM2/TL1/GXTVBB/GXL排序 | 这些边界对GXL21和GXLX2 2a的布尔结果一致 | 不因命中关键词就修改；其它表选择/调用仍独立检查 |
| 已有入口隔离 | HDR2内部函数残留原始G12比较 | 0045已在14个公共写入口等位置对GXLX2提前返回 | 需按调用链判断是否能到达，不能仅对内部比较做替换 |

其它命中仍留在清单中；没有完成语义确认的项默认待审，不标“全部安全”。启动固件/BL和用户态不在本轮全量C源码扫描范围。

## 构建前防回归

新增check-cpu-dispatch.py，对linux/media补丁新增的CPU相关代码行建立带补丁路径、文件路径、代码和重复计数的基线。新阈值、新文件、新补丁或额外重复需要显式审查；Actions在ARM编译之前执行。config/cpu-dispatch-review.json是**历史债务基线**，不是全量硬件正确性认证；它包含未决项，避免未来再无声增加相同问题。

这是一层关键词/差异门禁，不是C AST或控制流证明；宏封装和拆行变化仍需要代码审查。以后改CPU分发，先更新能力定义与相应矩阵测试，再审阅/更新门禁记录，不能删除门禁或自动重录来绕过。全量盘点可用scripts/audit-cpu-dispatch.py，参数为完整内核归档、两份固定Git tree、完整媒体源码、fixture目录及输出路径；它拒绝源码缺失、版本错误或Git blob不符。

GNU89/GNU99已验证55个实际谓词在CPU0..255结果不变；真实video侧DI写块4096组情形对照参考，GXLX2只保留旧DI写入、opt-out恢复原行为、其他CPU不变。0065的6272组真实硬件函数测试仍通过。整套补丁应用、维护DTS一致性与安装器检查通过。新增导出接口的ARM链接及新镜像实测仍待构建。

## 分阶段收口

1. **本阶段**：统一已知能力出处、两处DI下游修正、完整关键词盘点和前置门禁；提交，不再扩改。
2. **只读白盒小阶段已完成**：PPS last_line_fix确认为bit24，默认dummy写者已定位，formatter bit29/PPS旁路历史阴性已找回。见[详细记录](soc-gxlx2/VPP-MIF-PPS-NOTES.md)。等正在构建的0065/0066默认DI结果后，按实际残留特征再选试验；不继续盲改下游。
3. **再下一阶段**：单独审计外置解码模块get_cpu_major_id分发及DI_MULTI绑定；不与VPP批量切换混装。

当前盒子未因本轮操作播放、重启或改配置；仍是旧内核。需要完整可部署产物时选decoder/image，source_trace关闭。先验证0065/0066默认DI能否完成隔行首帧、连续输出与Stop/replay，再扩大格式回归。
