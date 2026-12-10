# A11-02 中文、时区和 IPTV 首启与升级

2026-12-10，仓库基准 `125fb55bac`。比对 run47465732933 的已部署 SYSTEM、其部署后 RPC、当前 decoder 最终镜像 hook 和同版 Kodi 插件。该归档早于 IPTV 预装提交 `d5f9a207fc` 和自动播放默认提交 `740457a7b5`。

| 环节 | 已核内容 |
| --- | --- |
| 中文与字体 | run47465732933 内有 zh_cn 11.0.105、addon manifest 登记、Arial 字体文件与模板项。旧现场的中文方块在已加载中文资源时出现，切到 Estuary Arial 后用户确认恢复。CoreELEC 设置向导另有硬编码语言列表，0002 已加入简体中文，真实回调测试覆盖选择、重选及取消。RPC 已读到中文和 Arial，正式干净向导的文字渲染仍缺目视对照。 [向导和字体证据](../evidence/wizard-chinese-20261205/README.md) |
| 时区和格式 | 模板设置 China、Asia/Shanghai 与 Beijing (12h)，SYSTEM 的 tz-data drop-in 设置系统默认 Asia/Shanghai。已有 `/storage/.cache/timezone` 由服务的 EnvironmentFile 读入，优先于默认值。历史用户时区及本地时间读回已验证，具体 12 小时显示须在干净首启确认。 |
| 保留用户配置 | 从 SYSTEM 取实际 `kodi-config` 的复制分支，在临时 profile 执行。无用户文件时复制模板，有原文件时逐字节保留。镜像 hook 也不重写 IPTV 实例或导入用户节目表。因此旧 boot 设置英文、禁用插件或改变启动动作时，保留配置升级需要按原 profile 的状态判断。 |
| IPTV 和自动播放 | 当前构建 hook 解包并登记 IPTV Simple 21.11.0.1 和三项依赖。四个库均为小端 ARM32，每个 DT_NEEDED 的文件名在同版对照 SYSTEM 有对应物；文件名核对不替代加载或插件 API 验证。启动动作 1 定义在新模板，使用 Kodi 原生播放电视功能，仍依赖用户导入可用频道。run47465732933 文件回读缺该启动项、IPTV 包和登记，部署后 RPC 却读到启动动作 1 及 181 个频道，与保留用户目录和此前导入相符。没有对该归档声称 IPTV 预装或启动即播放通过。 [部署证据](../evidence/firmware-47465732933-20261206/README.md) · [设置与导入](../CHINESE-IPTV-DEFAULTS-20261205.md) |
| 仓库 | Aliyun 配置进入普通 Kodi repository.xbmc.org，原 CoreELEC 仓库独立保留；内置 ARM32 插件使用固定包和摘要，首启无需从 Aliyun 获取它们。家庭频道和认证信息继续留在用户侧。 [配置及历史在线核验](../evidence/addon-mirror-20261205/README.md) |

## 最终镜像检查缺口

用实际 hook 和原样插件包复现。删除一项 `pvr.iptvsimple.so` 且保留清单项时，hook 拒绝。再从该插件的 metadata `files` 字典删掉与库对应的项，hook 成功并仍登记 IPTV Simple。最终校验核对登记包和所列文件，未独立要求最终 addon.xml 的 `library_linux` 路径列入清单并存在。默认 ZIP 叠加本身会校验原包、读取入口库，此缺口属于后续镜像文件与索引一起缺失时的验收漏报。候选从固定 ZIP 产生完整期望文件集，至少在最终阶段独立验证入口库和对应摘要，增加上述正负对照。

主机 `check-chinese-ui.py`、固定 image hook 两次运行和真实 SYSTEM 复制分支对照通过。Linux 专属 hwdb 实际生成未在 macOS 运行。下一实机验收需要带两项提交的同次镜像，使用独立的干净数据目录核中文、字体、时区格式、四插件加载、导入后原生自动播放，再用保留配置路径复核。当前没有操作设备。本批下一项 A11-03 审更新、引导与 AML 产物的成套关系，0067 独立验收。
