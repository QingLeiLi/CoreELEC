# 首次初始化语言列表缺中文

当前实机CoreELEC20261204061256/boot6428952f。中文resource.language.zh_cn11.0.105在SYSTEM里、addon-manifest已登记、Addons33 enabled1；Kodi RPC也确认enabled true。因此不是漏打语言包或网络下载失败。

根因：service.coreelec.settings固定revision e579bf72b6ec27871e05c2b926fe05c070496c0b的src/resources/lib/oeWindows.py:504 wizard_set_language使用硬编码langCodes列表，缺中文，独立于Kodi已安装语言扫描。Kodi语言设置中的现有资源名称是Chinese (Simple)。

源码修复0002-wizard-offline-chinese.patch：加入Chinese (Simple) / 简体中文；为当前语言未命中时初始化英文预选，避免langIndex未定义。加入decoder profile；installer已有settings前缀增量失效逻辑，仅重建CoreELEC-settings而非因此重建内核/工具链。新增同revision原始oeWindows fixture；check-chinese-ui执行真实wizard回调覆盖英文选中文、中文重选、未知当前语言取消、选回英文。

运行时处理：仅通过kodi-send SetGUILanguage(resource.language.zh_cn)切换现机语言，不复制/替换settings插件，不重启。随后RPC locale.language已是resource.language.zh_cn；日志UTC16:31:55加载中文language information和strings。字体/屏幕实际渲染待用户观察。新wizard源码还未构建/部署，不能把此次语言切换记为新向导实机验收。

## 默认中文与上海时区（同日用户要求）

默认值统一定义在scripts/language-image.py的REGIONAL_DEFAULTS：语言resource.language.zh_cn，地区Beijing (12h)，时区国家China，时区Asia/Shanghai。最终image hook合并/usr/share/kodi/config/guisettings.xml，保留其他模板设置；上游kodi-config只在用户guisettings不存在时复制，因此已有用户选择不会被升级覆盖。默认项不带default=true，避免Kodi以原英文默认值覆盖。

系统时区通过tz-data.service.d/20-e900-region.conf的Environment=TIMEZONE=Asia/Shanghai设默认；原服务EnvironmentFile=/storage/.cache/timezone优先级更高，因此后续用户选的其他时区继续生效。没有改NTP或RTC。

现机通过Kodi正式Settings.SetSettingValue依次设置China、Asia/Shanghai、Beijing (24h)，三个RPC均true；保存TIMEZONE=Asia/Shanghai，/var/run/localtime指向/usr/share/zoneinfo/Asia/Shanghai，date为2026-12-05 00:37:55 CST。中文已在上一项加载。

测试：check-chinese-ui通过模板合并/去default标记、重复执行、其他模板项与现有用户文件保留；check-hwdb-image使用当前固定image参考，通过真实language+hwdb组合hook两次执行。Linux真实systemd/hwdb生成与新镜像首次启动待下一构建验证；默认值改动是image组装，不要求因此重新编译内核。

用户随后指定12小时制：默认locale.country已改为Beijing (12h)，现机Kodi设置返回true；以上24h实测保留为变更前历史记录。中文与上海时区不变。

## 中文方块：字体集遗漏，实机已恢复

用户反馈中文小方块。运行日志显示zh_cn资源加载成功，但语言切换后LoadFontsFromFile仍加载Estuary的Default字体集。实机内置arial.ttf约4.4MiB、Font.xml已有Arial字体集，无需新增下载字体。

通过Kodi正式Settings.SetSettingValue将lookandfeel.font设Arial，返回true；RPC回读Arial和zh_cn，日志2026-12-05 01:13:21确认加载Arial。用户随后明确反馈“恢复了”，本轮实际中文显示验收通过；没有重启/重载系统。

源码REGIONAL_DEFAULTS加入lookandfeel.font=Arial，中文/12小时制/上海时区一并作为新用户模板默认；既有用户的自选字体仍不覆盖。补上默认值独立预期断言。check-chinese-ui和真实language+hwdb组合hook测试通过；新默认仍待下一完整镜像首启验证，现机已实际恢复。
