# 47465732933 已部署到 eMMC 并软重启

2026-12-06，用户“现在直播有问题，你把新构建先部署上吧”，随后指定 Downloads 中的 `e900-decoder-image-47465732933.zip`。完整 artifact 官方摘要一致；使用该本地包，不等待网络下载。

来源：Actions run 47465732933，port commit `1a68a651174c245dfdc427cfcfb600b9bf3b7b60`，decoder/image 成功；版本 `21.3-Omega_devel_20261205021225`。本构建含0065 DI局部legacy策略及0066集中能力查询，不含随后d5f9a207fc的固件离线IPTV预装和740457a7b5的首次自动播放默认值；现有用户设置和/storage插件保留。

## 部署及回退

- 从同一USB镜像提取四个配套payload，内部DTB按既有mpt-rw转换，仍factory-v3/8-bit DDR/50MHz。转换后的设备树与上一版本相同。
- 旧boot `90c5eb80-56b7-412f-8152-e2af97d974a2`；备份 `/storage/e900-validation-47465732933/backup` 含boot.bin/env.bin和旧四文件。旧FAT组保留为 `.e900-prev474657-*`，维持运行中SYSTEM的旧inode。部署脚本限定这一boot/run，不能复用到别机/下一轮。
- 成套写入 `/dev/boot` 中既有Image/initramfs/DTB槽及 `/flash` 四文件；新文件放得进原读取长度，未写ENV、BL或MPT。用户storage不重建，不重置中文、频道、字体及过扫描。
- 已执行 `systemctl reboot`，新boot `c7decc5a-38b3-48aa-b224-ab14815022fe`，有线192.168.1.5 SSH登录确认新版本。当前 /flash 115.2MiB、/storage约3.5GiB可用。
- 回退需匹配恢复raw boot与FAT四文件。ENV本轮未写，不额外恢复ENV；不要仅回退SYSTEM。脚本运行错误有回退处理，不是断电原子升级。

## 实机已确认与待验

- Kodi active，真实启动日志 `E900-DI actual_cpu=2a policy_cpu=21 legacy=1 intr_mode=0 ic_id=4`；`di.e900_di_legacy=Y`、`bypass_all=0`，证明新策略默认生效，不是旁路播放通过。
- RPC语言zh_cn、字体Arial、startupaction=1、PVR频道181均保留。已经自动进入全屏视频、1920×1080@50Hz；Player.GetItem为CCTV-4欧洲高清。此为自动播放动作触发证据，不是用户确认音画正常。
- 当前启动日志未见本次筛查的MMC/EXT4错误或Oops；未做存储/PM/无线压力验收。Wi-Fi未单独验收，不因有线可达宣称双网正常。
- 下一等待用户反馈直播音画；若异常，同一播放状态读DI pre IRQ/ready/timeout及decoder，不先切旁路或改寄存器。首播/重播、1080i去隔行质量及多频道仍待验。

配套来源、部署jsonl、新启动JSON和dmesg见同目录。完整镜像和提取文件保留在仓库外 cloud-artifacts/47465732933；用户原始ZIP仍在Downloads。

后续用户明确仍黑；已取得新DI完成中断故障窗口，见[DI-BLACK.md](DI-BLACK.md)。部署通过不等于直播修复通过。
