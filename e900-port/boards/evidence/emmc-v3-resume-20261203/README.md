# 原厂MMC V3 / 8bit DDR休眠恢复：单轮通过

2026-12-03，用户明确“你先做休眠唤醒的”，此前已授权无人值守、失败回家救援。仅一次mem，没有第二次挂起、重启、降频/调相位、BL/ENV写。实际run47076789435/61df，新boot仍ab350b4b。

## 实际休眠与唤醒

起始V3/8bit DDR52/1.8V/49.8MHz，无CRC，BTfaultN，双网和服务正常。独立有线netconsole READY与锁内存驻留程序READY/REQUEST实收，唯一os.write(mem)，45秒固件兜底，主机握手后20秒向有线MAC02:c9:28:d4:bc:8f发5个Magic。

实际固件returned0、深睡18.965秒；整个mem调用21.264秒返回，读取固定DT exit_reg0xc810023c为0xa3b01000，高四位原因10=ETH_PHY，**本轮由有线唤醒，早于timer，不是屏保或未入睡**。不构成WoWLAN验收。

## eMMC最关键结果

- powered-before-reset：ios400kHz、width0/timing0，CLOCK1000033c、DELAY1/2/ADJUST均0；V3布局生效。
- resume reset ret0；reset-complete：50MHz/actual49.8MHz、ios width3=8bit、timing8=DDR52；CLOCK1000024a、CFG00804896、DELAY1/2/ADJUST均0，与休眠前正常态相同。
- 休眠前/恢复中/恢复后读写，CRC、req failed、EXT4/I/O错误均0。
- 恢复后两次各32MiB O_DIRECT，摘要均匹配本次raw boot已写入组e81a0e44…，63.78/63.95MiB/s；1MiB普通文件写入+fsync+O_DIRECT回读一致、临时文件已删。没有写原始块区域。

[读取及配置对照](post-resume-read-write.json)、[固件原因/网络/清理](postcheck.json)、[完整新boot内核](after.dmesg.gz)。读取脚本复用上一阶段verify-v3.py；结果中suspend_performed=false指**该读写脚本未额外休眠**，本轮真实mem由ram-once.py执行、returned.json及PM日志证明。

## 无线与服务、清理和证据边界

WCN恢复irq47 high/type4重放ret0；BTfd09 ACK收到，Wi-Fi channel8回调ret0。Kodi/ConnMan/蓝牙active，eth0与wlan0各自绑定接口对网关2/2，HCI faultN。没有实测蓝牙遥控HID，也没有用户画面反馈；HPD0，不能把本轮当老电视兼容通过。

timer0/tracernop/printk1 4 1 7/freeze_hciN均已读回。四CPU trace overrun/commit overrun/dropped全部0，kmsg overrun0。恢复最早时独立UDP发送报10次ENETUNREACH，不能声称恢复数据全由UDP实收；随后同boot SSH取回完整tmpfs trace/kmsg/returned/stats，内核及数据未丢。未为日志发送失败叠加PM。

## 判定与下一步

本版原厂组合**软启动、短读写、一次真实休眠+有线唤醒后的存储恢复通过**，不再调频率/相位。尚待用户断电冷启动，以及长期使用观察；单轮不等于永久无故障。Wi-Fi唤醒新适配仍未构建/部署，另线处理。当前盒子双网在线、菜单服务active；未再次休眠。
