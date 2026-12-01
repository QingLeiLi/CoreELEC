# 旧机原厂备份与当前借用BL的离线对照

日期：2026-12-01。目的：检查原厂固件是否能直接补齐深睡有线WOL；本轮没有操作盒子、挂起或写任何固件。

## 来源与适用边界

原厂来源为用户指定的旧机目录`IPTV/backup/1055E4A92BD1（旧）/emmc_image/`，备份摘要标记2026-05-04。读取emmc_full_backup.img.gz前4MiB，跳过512字节取2MiB bootloader容器，gxlimg离线extract并解密BL30/BL301。boot0、boot1压缩备份的前4MiB与整盘镜像前4MiB完全相同；这是文件内容对照，不是本轮对硬件三个启动区域的独立读取。没有展开/校验整个7.28GiB备份或把摘要当作校验结果。

借用固件基准是此前E900V22E-YYFROM提取的bootloader.PARTITION；此前实时mmcblk0首4MiB快照在512字节偏移处与该容器一致。**本轮没有重新读取当前eMMC或SRAM**，所以“当前”指既有借用基准，不能把它冒充新的在线身份确认。之前文档“本机早期备份BL301”指刷借用系统后的快照，不能称为原厂；本次才检查用户旧机原厂备份。

提取文件保留在仓库外`../trial-build297/factory-bootloader-offline/`，原始备份未修改。仓库只保存[manifest与关键反汇编](evidence/build297/factory-bootloader/manifest.json)。gxlimg为本地已编译工具，反汇编capstone5.0.9、ARM Thumb模式，按回调注册、PC literal与真实控制流确定函数范围，非仅靠字符串搜索。

## 已确认差异

| 部件 | 原厂与借用对照 | 含义 |
| --- | --- | --- |
| 整体2MiB容器 | 不同：原厂a92fa19c…，借用e983a555… | 两者不是同一套固件 |
| BL2、BL31、BL33容器 | 不同 | DDR/安全固件/U-Boot不应未经验证整套互换；本轮未判断其功能差异 |
| BL30解密正文 | 29696字节完全相同，SHA256 85c5663a6cdf8056901d3bf86e99c3893b515b75ab5eb707ea6420879d61c498 | 已有BL30 IRQ转发/调用契约分析适用于这份原厂正文；密封容器不同不等于执行代码不同 |
| BL301解密正文 | 原厂8192字节，借用8704字节，不同 | 板级待机固件存在差异，需逐函数检查 |
| get_wakeup_source回调 | 原厂1000a7b8与借用1000a770的66字节完全相同 | 网络wake能力表没有因换回原厂而增加 |

## 原厂实际唤醒逻辑

BL30加载地址与BL301内部literal吻合，基址1000a400。原厂power_ops初始化1000aa48；literal1000aaa0为1000b655（Thumb detect_key），1000aaa4为1000a7b9（Thumb get_wakeup_source）。

get_wakeup_source：关机mask0xd4，挂起mask0x1d4；有IR2、BT4、power6、timer7，挂起另有CEC8；**不报告Wi-Fi source bit5/ETH_PHY source bit9（ETH返回原因是10）**。两组GPIO记录也与借用回调一致：AO输入2/IRQ46，非AO输入97/IRQ8。此处是固件记录的编号，不能未经交叉就当作Linux GPIO编号修改。

原厂detect_key完整函数1000b654..1000b75e，轮询共享槽后按CEC、timer、IR、AO电源键退出，明确返回8、7、2、6；未发现Wi-Fi5或Ethernet10专用分支，也没有借用版的BT wake打印分支。回调表宣称BT能力与实际专用处理并非一回事，更说明能力mask本身不能当功能通过。此范围不等于证明所有固件间接调用/内联路径绝不存在，但与相同BL30、相同无网络mask及现有深睡Magic失败结果一致。

## 结论与下一步

用户指出当前BL非原厂是正确的，先前借用BL的结论不能直接代替原厂分析。本轮补齐来源后，**没有证据支持直接恢复原厂BL就能实现深睡WOL**：原厂相应能力回调逐字节相同，实际注册待机循环也缺少网络退出分支。原厂BL可作为板级电源/DDR适配参考，不应只为WOL盲目回刷。

浅休眠已有关闭BT条件下的Magic单次恢复，可继续用无包对照/重复验证作为不改BL的替代。若必须实现深睡：利用社区ETH IRQ23/shared-slot10/reason10实现作参考，先对齐原厂BL30转发、BL301表/处理、SRAM布局和原厂电源时序；不能只改mask，也不能直接注入社区Generic21（入口1000a000与本机1000a400不同）。需要形成可审阅离线修改、校验打包及恢复方案后，再单独决定是否授权写入。Linux深睡恢复的WCN问题亦未解决，网络唤醒入口和系统恢复必须分别验收。
