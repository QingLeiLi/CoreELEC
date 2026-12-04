# 首次初始化语言列表缺中文

当前实机CoreELEC20261204061256/boot6428952f。中文resource.language.zh_cn11.0.105在SYSTEM里、addon-manifest已登记、Addons33 enabled1；Kodi RPC也确认enabled true。因此不是漏打语言包或网络下载失败。

根因：service.coreelec.settings固定revision e579bf72b6ec27871e05c2b926fe05c070496c0b的src/resources/lib/oeWindows.py:504 wizard_set_language使用硬编码langCodes列表，缺中文，独立于Kodi已安装语言扫描。Kodi语言设置中的现有资源名称是Chinese (Simple)。

源码修复0002-wizard-offline-chinese.patch：加入Chinese (Simple) / 简体中文；为当前语言未命中时初始化英文预选，避免langIndex未定义。加入decoder profile；installer已有settings前缀增量失效逻辑，仅重建CoreELEC-settings而非因此重建内核/工具链。新增同revision原始oeWindows fixture；check-chinese-ui执行真实wizard回调覆盖英文选中文、中文重选、未知当前语言取消、选回英文。

运行时处理：仅通过kodi-send SetGUILanguage(resource.language.zh_cn)切换现机语言，不复制/替换settings插件，不重启。随后RPC locale.language已是resource.language.zh_cn；日志UTC16:31:55加载中文language information和strings。字体/屏幕实际渲染待用户观察。新wizard源码还未构建/部署，不能把此次语言切换记为新向导实机验收。
