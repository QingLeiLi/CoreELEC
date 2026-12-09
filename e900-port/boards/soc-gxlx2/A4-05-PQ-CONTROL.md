# A4-05：PQ使能、过滤缺陷和覆盖顺序

2026-12-09；基准 `7cccebe6db`，有效内核补丁至0067。只读审查/主机模型；没有设备操作或改变默认补丁集。**本批发现明确的软件保护缺陷，候选修正仅作为审查附件，未安装。**

## 已确认：legacy VADJ2的表加载保护与真实写者不一致

`vpp_pq_ctrl_config` 和 `amvecm_vadj_latch_process` 一致使用：

```text
legacy：VPP_VADJ_CTRL(1d40).bit0 = VADJ1 enable
        VPP_VADJ_CTRL(1d40).bit2 = VADJ2 enable
G12：  VADJ1_MISC / VADJ2_MISC 各自bit0
```

但 `skip_pq_ctrl_load` 的legacy分支存在两处相连的问题：

1. VADJ2关闭时，检查的是 **VPP_VADJ2_Y(1d44).bit0**，不是CTRL.bit2；会保护错误的亮度/对比度数据位，同时漏掉真实使能位。
2. VADJ1关闭且表项地址为CTRL时立即返回bit0保护；即使把VADJ2判断改对，如果仍提前返回，也无法保护共享寄存器的bit2。两个VADJ同时关闭时应累计得到mask=5。

这不是“CPU ID大所以看着可疑”，而是过滤器与两个真实使能写者直接矛盾；GXL和GXLX2默认legacy都受影响。

**具体反例**：PQ配置两个VADJ均关闭，CTRL原值0，外部VCBUS表项mask=5/value=5。原过滤器只保护bit0，amcm去掉保护位后仍可把bit2写成1，结果CTRL=4；候选保护mask=5后结果仍0。另有仅VADJ2关闭、VADJ1开启的情况，原过滤器对CTRL完全不保护。

必要触发条件包括：实际加载带相关使能位的外部表、相应PQ状态、表类型/掩码和提交时序。**没有证据表明当前盒子黑屏时加载了这样的表**，更不能将VADJ使能错误直接等同于VD1无像素。

## 候选修正及测试边界

[candidate.diff](../evidence/a4-05-pq-control-20261209/candidate.diff)把legacy CTRL处理合并，按两个开关累计bit0/bit2；保留G12独立MISC.bit0规则，去掉错误的Y.bit0保护。它位于证据目录，**不在patches/linux，不会被installer选中，不需要重构建**。没有把它写成“已修复固件”。

实际原过滤函数和候选函数并行编译，128个数值CPU、四组开关、三个DV保护模式、八地址，共12288组。820组差异全部限定在legacy CTRL/Y目标；G12分支和其余测试地址输出一致。所有候选CTRL掩码符合两个真实写者的位定义；候选对当前有效源码dry-run可应用。数值CPU矩阵并不代表每个ID都对应真实芯片；未做完整ARM内核、amcm事务/RDMA或实机验证。

这个候选只修表加载保护，**不解决所有直接写者之间的控制权问题**，不能据此声称PQ关闭状态一定持久。

## 已确认的后写与控制权

`amvecm_on_vs` 中，色度系数消费者先写矩阵并强制VADJ_CTRL.bit0=1；然后 `amvecm_video_latch` 依次处理CM表、其它PQ latch，最后处理显式VADJ_EN开关。因此：

- PQ ioctl先设置VADJ1关闭，之后新的COLOR请求仍可能直接把它打开；该直接写不经过skip_pq_ctrl_load。
- 同一轮已有显式VADJ_EN=off请求时，后面的开关latch可以再次关掉；但将来新的COLOR请求仍可重新打开。
- 实际函数顺序模型复现CTRL `0→1→0→1`。这证明存在多个有效写者，**尚未确定产品预期的优先级**；不能擅自规定PQ全关应压过用户色彩控制，或者反过来。
- 当前OTT的pq_cfg初始表为全0，但GXLX2的init_pq_setting在完整提交之前返回；不能把软件表全0当成硬件已全关。A4-04模型恢复的是系数及请求状态，不等于所有使能所有权都已验证。

## Dolby bypass/恢复的精确含义

`dv_pq_ctl` 的三种模式：BYPASS使用dv_cfg_bypass但保留pq_cfg.vadj1_en；CERT使用完整bypass配置；REC重新应用 **pq_cfg软件配置**。它不是读取当前硬件快照再原样还原，也不恢复刚才其它接口直接写入的全部状态。

实际函数模型在pq_cfg两个VADJ开启、bypass配置全关时复现：BYPASS→CTRL=1/模式2，CERT→CTRL=0/模式1，REC→CTRL=5/模式0。该结果不是本板实际启动过Dolby的证据；A2-03的DT匹配限制仍适用。完整PQ函数还直接写SR相关寄存器，其能力保护属于前述手工/可选入口待办，不能拿本批模型认证这些访问。

## 验证范围与下一步

主机使用真实PQ配置、DV切换、过滤、VADJ开关和中性色度函数，MMIO及DNLP/CM/白平衡等子模块为替身；没有验证它们的真实副作用。源码及模型见[证据目录](../evidence/a4-05-pq-control-20261209/)的source-evidence.json、model.json、trace.txt.gz；CTRL表写反例见regmap-effect.json。重跑：`audit-pq.py /path/to/effective-kernel /tmp/e900-pq-audit`。

本批无默认行为改动，0067仍先独立实测。表过滤缺陷已具备最小候选，后续并入修复时需独立提交/受影响CPU检查及ARM编译，不在本轮默默启用。下一A4-06核白平衡/增益偏移与矩阵使能的共享位及恢复写者，继续区分“系数正确”“使能有效”“后写未覆盖”。
