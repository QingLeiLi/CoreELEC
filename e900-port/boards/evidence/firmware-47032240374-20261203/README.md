# 47032240374 配套内部升级与首启验证

2026-12-03，用户“云端构建好了，先验证固件吧”。本轮不继续儿童管控开发、不播放/休眠，不要求用户立即在电视前。

## 来源及实际部署

- Actions成功run `47032240374`，artifact `15691128012`，源码 `f718b9d7b0d93787751e19455d137cedbaa8350e`；完整image成功且准备标记为true。
- 运行版本 `Amlogic-ng.arm-21.3-Omega_devel_20261203040615`；实际新boot `84d46e6f-679e-4ba8-aaa1-6f69486f46a7`。
- 本机下载归档：`cloud-artifacts/47032240374`；配套抽取：`aml-burn-work/inputs-47032240374`。
- eMMC接入沿用4-bit/50MHz controlled MPT RW；新产物DTB仅按既有工具启用该接法，保留本轮0x10000 PSCI等全部其他内容。
- 仅更新`/dev/boot`、FAT中Image/uInitrd/DTB/SYSTEM，以及ENV首64KiB中的`start_emmc_autoscript`。旧槽偏移和其他ENV键保持，initrd读长由0x3b7a00增到0x3b7c00，避免新initrd截断。写入均读回一致，ENV记录外尾部一致。
- 没有写BL、MPT、data，没有修改启动参数、显示策略、无线连接参数或蓝牙bond，没有重装/清空Kodi配置。更新脚本为本boot/本run专用记录，非通用发行升级器。
- 旧配套及原始boot/env位于设备`/storage/e900-update-47032240374/backup`；当前正在运行的新SYSTEM之外，FAT仍保留`.e900-prev470-*`。旧ENV含本机身份，不能公开分发。更新记录见deployment.jsonl。
- `/flash`只读，余115.4MiB；`/storage`余3.7GiB。保留回退组，暂不删除。

## 已实测

| 项目 | 结果及范围 |
| --- | --- |
| 内部启动 | 新内核/新SYSTEM进入实际eMMC，SSH返回；这是软重启，非断电冷启 |
| Kodi | active，JSON-RPC21.3，Home窗口10000，无正在播放；不是电视像素验收 |
| 中文 | 官方resource.language.zh_cn 11.0.105已启用，资源存在；未修改用户所选语言，中文页面/字体尚未目视 |
| 蓝牙 | bluetooth active；新e900_bt_transport_stats存在，372批/372节点/372提交，错误及短写全0；multi=0，仅证明本轮单节点路径，未覆盖多节点或遥控配对 |
| PSCI | 实际运行DT属性65536即0x10000；没有触发PM/WOL |
| Wi-Fi | 原连接自动恢复.102，绑定wlan0对网关2/2成功 |
| 有线 | .11、carrier1、链路up、MAC与无线不同、收发错误0、WOL g；绑定eth0对网关0/2，未通过通信验收。两网同网段，默认路由优先无线；不能仅凭链路或SSH到.11判有线正常，原因待分离验证。本轮未改路由/停无线 |
| 失败服务 | systemctl --failed为空 |
| 启动计时 | 新完整日志报告已生成并持久保存，软件GUI交换87.733秒；其中HDMI无disp_cap等待61.46秒。不是上电到实际菜单耗时，ROM/BL及物理像素仍未测 |

## 停止边界与下一项

HDMI实时HPD=0、ready=0，本轮未要求用户看屏幕后自动播放；已异步询问是否方便。下一等接好HDMI和用户明确方便，先确认菜单，再普通SDR首播/重播，中文设置及蓝牙遥控分别验。不得将服务/语言插件存在当成界面正常或蓝牙已修复。暂不休眠、发WOL、删除bond、关闭Wi-Fi或改显示寄存器。

内核日志仍含启动SDIO短时resp_timeout随后reinit，以及已知其他驱动消息；保留snapshot原文，不凭正常联网宣称这些历史问题永久修复。正式完整AML线刷验收仍未完成，此次内部升级不是Windows烧录测试。
