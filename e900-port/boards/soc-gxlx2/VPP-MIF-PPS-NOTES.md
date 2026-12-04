# VPP/MIF/PPS白盒小阶段：只读记录

2026-12-05；基准cd41cd4757。用户正在构建，本轮不增加补丁、不操作盒子、不重播或写寄存器。函数位置与源码哈希见[source-index](source-index-20261205.json)。

## A. VD1/VD2格式器bit29

有效源码`video_hw.c`的`vd1_set_dcu()` / `vd2_set_dcu()`先生成并提交完整formatter值；当TXLX或>=G12A时，又对对应`viu_vd_fmt_ctrl`置bit29。GXLX2因2a满足条件。legacy寄存器为VIU_VD1_FMT_CTRL=0x1a68、VD2=0x1a88；G12表为0x3218/0x3238。寄存器索引不是CPU物理字节地址。

目前固定头文件给出了地址和其它formatter字段，但本轮未找到可独立确认bit29语义的GXLX2定义。因此只称“formatter bit29”，不赋予猜测名称。不要与VD1 GEN的bit29 RESET_ON_GO_FIELD，或VIU_MISC_CTRL0的bit29同步来源混淆：它们是三个寄存器的不同字段。

**已有有效阴性，不安排重做**：历史诊断191–194在legacy MIF/VPP下，仅跳过两处bit29写，提交值从0x20310c11保留为0x00310c11，H264仍黑。菜单未按确认、未验证，不能写成菜单故障。这排除了它单独解决当时黑屏，不证明bit29在新隔行/DI场景绝对无影响；只有新证据指向格式器才重开。

## B. PPS last_line_fix

调用链：`config_vd_pps()` / `config_dvel_pps()` → `scaler_setting_s.last_line_fix` → `vd_scaler_setting()` → `vd1_scaler_setting()` / `vd2_scaler_setting()`。

两处配置在>=G12B时置true，GXLX2会命中；写者只在对应sc_top_enable路径把`VPP_PPS_LAST_LINE_FIX` OR入新构造的sc_misc_val。固定video.h明确该宏为BIT(24)，其后整值经VSYNC接口提交到VPP_SC_MISC（0x1d19）或VD2_SC_MISC，附带当前misc偏移。设置标志不等于本次实际写出，提交也不等于硬件完成。

这是PPS最后一行相关的配置字段，不是VD1总使能，不应称“硬解开关”。相邻DI_MULTI scaler源码还把DI_SC_MISC的bit24命名last_line_repeat，并有解决green line的注释；**那是另一模块的寄存器，不能拿它替代VPP bit24的GXLX2硬件定义**。

主线v6.18 VPP初始化配置bank长度及video scale out，并未在该初始化语句设置bit24。但初始化和逐帧缩放提交不是相同场景，主线未置位不证明CE应无条件清零。历史原尺寸试验确认清PPS top后仍黑，只能说明当时PPS路径旁路不足以修复，不能代替对bit24能力的验证。

剩余缺口：GXLX2该位真实支持/行为、已正常逐行场景的相同寄存器值、隔行DI修复后是否仍有末行/缩放特征异常。未找到这些证据前不改分发、不新加一个“>=G12B排除GXLX2”试猜。

## C. Dummy data不是只有一个写者

源码旧`video_hw_init()`里，TXLX或>=G12A时写VPP_DUMMY_DATA=0x4080200。但**当前GXLX2默认gxlx2_hw_init=true时，函数入口就转到gxlx2_video_hw_prepare()并返回**。真正完成硬件配置的延迟函数在VC/HHI/DMC总线与probe等条件满足后，直接调用gxlx2_hw_write(step4, VPP_DUMMY_DATA, 0x4080200)。

所以只替换旧函数的CPU判断不会改变默认GXLX2写值。若后续确需更正，必须同时审计延迟完成路径、fallback原路径、post_blend_dummy_data_update等后续写者，以及DOLBY_PATH_CTRL/数据模式/位深，不是改一个if。

仅按常见打包字段做算术：0x4080200按3×10bit分组为(64,512,512)，0x108080按3×8bit分组为(16,128,128)。两者都可表达对应位深的有限范围黑色；**算术不证明本机该寄存器实际采用哪种位宽**。

主线GXL分支写的是VPP_DUMMY_DATA1=0x108080；GXM分支还配置VIU_MISC_CTRL1/VPP_DOLBY_CTRL，再写DATA1=0x1020080、DATA=0x42020。不能把不同地址、不同模式下的数值直接互换。dummy/background配置也不等于整个活动视频数据，不能因背景色可能不同就把黑屏或偏灰归因于此。

## D. 下一轮如何用这些记录

1. 当前正在构建的0065/0066先验默认DI首帧完成、pre IRQ/ready持续进展、隔行画面及Stop/replay；当前故障已明确在DI pre无完成处，不先泛改PPS。
2. 若新内核默认DI仍超时，先比首次提交和恢复前DI快照，不把这三项下游配置当上游pre无完成的充分解释。
3. 若DI完成且视频可见，只对实际残留特征选项：末行/缩放异常才核对PPS bit24，边缘/背景颜色才核对dummy，格式取样异常且已有新证据才重开formatter。
4. 实机前先规定同流/同初态/唯一变量、实际寄存器读回、完成/画面判据、回退。没有新证据不重复历史阴性，不修改公共VPP函数来一次翻转全部分支。

本小阶段结论：明确了函数、bit24与默认有效dummy写者；找回bit29和PPS旁路的历史阴性。没有新硬件结论，也没有要求用户为本文重新构建。
