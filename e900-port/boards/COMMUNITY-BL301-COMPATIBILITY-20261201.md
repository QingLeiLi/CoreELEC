# 社区BL301能否直接用于E900V21C

2026-12-01。结论：有可借用的有线唤醒实现，**没有已验证可直接使用的GXLX2/P291成品；本机应做板级移植，不能把Generic_21直接注入**。本轮仅离线阅读/反汇编，未构建、注入、改启动链或写eMMC。

## 对照对象

CoreELEC/bl301的amlogic-ng-on-gxl分支，本地固定62f9f401a3f9f8e6c4db6b396326913204a35a94。源码可审阅且使用arm-none-eabi工具链编译Cortex-M3待机小固件，不需要编译整套Linux/CoreELEC。Generic_21和Generic_21_p241_p281是现有GXL配置；该分支的板型/配置没有GXLX2/P291定义。本次公开检索未找到可核验的E900V21C/S905L3B深睡WOL成品，不把其它同SoC安卓启动成功帖子当WOL验证。

官方wiki公开支持表列GXL0x21，未列本机0x2a，且要求至少Android7.1并标注GXL实验性；本机借用安卓4.4.2和不同SRAM布局均不满足直接套用依据。版本要求本身不是无法移植的证明，但足以否定官方工具已经覆盖本机。

- [官方说明](https://wiki.coreelec.org/coreelec:bl301)
- [固定源码](https://github.com/CoreELEC/bl301/tree/62f9f401a3f9f8e6c4db6b396326913204a35a94)

## 已对齐与实际阻碍

| 项目 | 社区GXL | 原厂/当前借用基准 | 判断 |
| --- | --- | --- | --- |
| Cortex-M3/Thumb任务入口 | 三个secure/high/low跳转槽 | 同类三入口布局 | 架构有移植基础，不等于二进制可替换 |
| 起始地址 | config.h：1000a000 | BL30入口/BL301内部literal：1000a400 | 差1024字节，不能只移动文件；需重新链接并核对BL30加载契约 |
| 共享内存 | IRQ base1000d380；secure请求d400/响应d600 | 对应地址相同 | 有复用接口基础；两者RAM上界d400相同 |
| 有线能力声明 | ETH_PHY_WAKEUP_SRC=1<<9 | d4/1d4，无bit9 | 本机需补表，但仅补表不够 |
| 有线退出处理 | pwr_ctrl.c325..328：IRQ槽10值23时返回原因10 | 注册detect_key无此分支 | 社区这段是可借鉴的具体实现 |
| BL30 IRQ配置/转发 | 社区BL301依赖BL30填共享槽 | 本机配置函数3ca4..3d34只处理GPIO记录、timer/IR/CEC；直接IRQ转发调用表也无ETH23→slot10 | **更换BL301不能自动补BL30链路**；完整间接调用仍需审计，不宣称已排除所有隐藏路径 |
| CPU电压请求 | generic_gxl1120mV | 原厂VCCK开启请求1100mV | 不直接替换板级电源策略 |
| VDDEE请求 | 恢复1000mV，睡眠800mV | 原厂恢复1070mV，睡眠850mV | 保留原厂时序与值；两侧PWM表最低860mV，800/850请求均会选首档860，不能把请求值写成实测电压 |
| BT/Wi-Fi | GXL默认BT和外部GPIO WOL宏被注释；Wi-Fi无已确认实现 | UWE5621，深睡恢复已观察WCN ACK失败 | 有线支持不等于蓝牙/WoWLAN支持，更不修复Linux WCN恢复 |

编号纠正：ETH唤醒**返回原因10**、能力**bit9**、外部GPIO ETH能力bit10、共享IRQ槽10、M3 IRQ号23分别是不同空间。旧wake-contract字段ethernet_phy_10错误混用，已更正。原厂mask不含bit9或bit10，网络能力缺失的结论不变。

## 为什么不是开CONFIG_WOL就行

include/configs/generic_gxl.h的CONFIG_WOL是外部GPIOZ15/IRQ_GPIO1路径，当前注释；本机是SoC内置百兆PHY，不应盲开外部GPIO。内部PHY路径在get_wakeup_source中声明bit9，detect_key末尾无条件检查IRQ_ETH_PHY槽。前提是BL30真的使能ETH中断并转发到该槽。还要确认本机M3 IRQ23确实对应需要的PHY/MAC唤醒信号，不能把Linuxeth IRQ26/GIC硬件40直接映射为M3 IRQ23。浅休眠Magic成功证明Linux侧可工作，不证明这条深睡路由存在。

## 可实施的最小路线

1. 优先保留本机BL2/BL31/BL33、DDR及原厂电源/DVFS逻辑，只补深睡网络链路，不换整套社区U-Boot。
2. 以本机BL30为准核清NVIC入口/handler注册和IRQ23路由；确认仅缺enable/共享slot转发，还是需要不同M3 IRQ。先生成离线补丁和反汇编前后差异，不直接刷。
3. BL301保留本机a400布局/板级逻辑，参考社区增加bit9能力声明、对应slot消费与退出原因10；核对扩大后的段边界/共享区和原厂返回ABI。仅有社区301而BL30路由未补，判不具备实测条件。
4. 离线容器回包解包确认保留未改部件，形成可回退方案；写固件另行授权。实机先BT关闭，深睡/静默窗/Magic/原始PM日志按顺序验，再单独解决WCN恢复及BT开启场景。

当前交付是兼容性结论和原始反汇编[evidence](evidence/build297/community-bl301/)，不是已构建/部署的修复。本机仍沿用原固件，深睡WOL未通过。

## 最小移植v1已经形成离线候选

用户“开始吧”后完成源码化Thumb钩子、固定输入构建器和指令级仿真，并非整套Generic替换。保留的是当前借用版BL30/BL301全套板级逻辑，**没有切回不同的原厂BL301**；原厂仅作对照。详见[源码/可复现命令](../firmware/wol/README.md)和[原始验证结果](evidence/build297/wol-port-v1/verification.json)。

本轮新增确定事实：BL30向量表IRQ23位置偏移9c指向默认异常1000016f；已存在timer/IR/GPIO/CEC使用专用转发处理器。最小候选补此向量及处理器，沿用vendor IRQ bookkeeping/scheduler exit，先mask避免电平中断风暴再向d3a8(slot10)写23；休眠配置和退出清理均只在source bit9开启时执行。BL301只在suspend_from非零时增加bit9，旧poweroff能力保持；原loop无ETH时重放两条被替换的load，ETH时消费slot并进入原返回尾声输出reason10。

Unicorn2.1.4已执行真正生成的Thumb字节，验证原回调vs新回调完整256字节响应（仅挂起时source多bit9）、NVIC使能前清slot/pending、屏蔽IRQ后发布、非ETH fallback、原返回尾声/ABI和错误输入拒绝。keystone0.9.2汇编、capstone5.0.9反汇编。NVIC器件行为和部分原BL30调用被模拟/截获，不是硬件通过。两段加密解密后完全相同；未重包完整FIP或生成AML烧录包。候选文件在仓库外trial-build297/wol-offline-v2；仓库保留源码、manifest/修改前后字节和反汇编。

**部署门槛仍未满足**：M3 IRQ23真实路由待核清。代码暂放原文件尾部零填充区；BL30原reset实际clear为5cf0..72d8，72d8..730c是初始化数据，730c是END标记（不是BSS结束），新增钩子位于7310之后。因此“文件长度包含这段/不被reset清零”仍不证明加载器复制END之后的字节。构建器和manifest明确标NOT_FOR_FLASH，不能凭仿真或加密roundtrip通过就注入。已进一步提取BL2/BL31只读分析；BL2可定位a400大小/段描述分配，但尚未闭环到M3 SRAM复制长度及尾部生命周期，不把这一段进展写成加载证明。下一先追清实际复制路径/原长度约束，必要时改为已有加载段内的受控布局，再做完整容器打包验证。没有实机挂起、网络/电源配置修改或eMMC写入。

## v2：已取消BL30尾部执行依赖，发送/接收与栈布局有实码验证

进一步定位本机BL31真实加载器10101244（文件有200头，不能把文件偏移直接加10100000）。BL31按长度/512块发送BL301，不扫描END；BL30真正的BL301接收器10002d10按长度copy至a400、计算摘要比较，验证通过才退出。指令仿真完整覆盖2400候选、2600边界、含中间END的数据和坏摘要；实际memcpy/memcmp执行，消息传输和hash被模型化，不冒充硬件认证。原ACK可在失败重试中出现，不能凭ACK判通过。

因此v2不再把新代码放BL30文件END之后。BL30保留原长度、END及所有向量初值，只改两处BL到新wrapper；五段新代码全部放BL301新增512字节c600..c800，BL301从2200增至2400。arm时才安装IRQ23向量，清pending后DSB/ISB再使能；disarm还原原向量。原注册函数实际执行验证source wrapper确实入表。旧v1候选/证据仅作历史，不能部署。

进一步执行原BL30九任务初始化100006cc：高SRAM栈写入cd80..d37c，不覆盖c600..c800；新候选完整接收后这一区域仍逐字节不变。原BL301 BSS clear c548..c548也不覆盖。解决的是软件侧启动复制/内存布局，不宣称实测了运行时栈水位。

新增pack-wol-offline.py从精确原2MiB容器提取→验证输入→加密新payload→FIPv2重包→再提取，确认BL2/BL31/BL33原字节不变、两新payload完整保留。产物在trial-build297/wol-offline-v4-packed，标记NOT_FOR_FLASH；不是AML烧录包，也没有写eMMC。原始发送器/接收器/栈反汇编、仿真和FIP结果见[evidence/build297/wol-port-v2](evidence/build297/wol-port-v2/)。余下主要门槛是IRQ23真实硬件路由、实际认证/执行及授权恢复方案，深睡Linux无线恢复另验。
