# Kodi 简体中文语言包

原样保存 Team Kodi 的 Kodi 21 / Omega 官方资源插件，用于离线预装。

- 版本：`resource.language.zh_cn` / `11.0.105`
- 来源：https://mirrors.kodi.tv/addons/omega/resource.language.zh_cn/resource.language.zh_cn-11.0.105.zip
- SHA256：`3afd256581ffb40c6439c8f55f00db747459d97b0e664f97b84aab6a81821a9a`
- 原始插件元数据、翻译归属保留在压缩包内；未修改其内容。

`scripts/language-image.py`检查摘要后将四个资源文件放入只读系统，并在最终镜像中登记插件。构建无需再次联网下载语言包。不覆盖已有的用户语言、皮肤或字体设置。


## IPTV 默认预装（2026-12-05）

`language-image.py` 同一镜像叠加/最终装配入口同时离线预装 IPTV Simple 及其三个必需依赖，写入系统 addon-manifest；不需要用户首次启动下载插件。来源是 CoreELEC 官方 `https://addons.coreelec.org/Amlogic-ng/21.3/arm/`，完整 URL、版本、SHA256 固定在脚本的 `IPTV_PACKAGES` 中，安装包原样保存，插件内元数据、许可证与上游源码链接保留。

- pvr.iptvsimple 21.11.0.1
- inputstream.ffmpegdirect 21.3.8.1
- inputstream.adaptive 21.5.24.1
- inputstream.rtmp 21.1.2.1

这是 Amlogic-ng / Kodi 21 的 ARM32 用户空间插件，不是 ARM64 插件。更换 CoreELEC/Kodi ABI 时必须重新核对版本；不能将本包复用到不同 Kodi 主版本。叠加时验证原包 SHA256、插件身份与 ELF ARM32 标记，最终镜像装配验证文件摘要、依赖闭包并登记全部四个插件。出处和逐文件摘要随固件存入 `/usr/share/e900/iptv-addons.json`。

新用户首次配置为简体中文、Arial 中文字体、上海时区、北京12小时制；已有用户语言、字体、视频校准和播放列表不覆盖。本轮旧系统原配置是英文/Default，实机通过 Kodi API 改回中文/Arial；下一次构建中的首启默认值不等于会重置已有配置。

固件仅预装插件，不内置某户运营商的频道、过期节目表、认证令牌或网络路由。用户自己的 M3U/XMLTV 仍须导入。可从“电视”进入频道列表。本轮真实导入181个频道并经RPC确认；当前节目播放质量与DI修复验收另行跟踪。

主机检查覆盖资源叠加、首次默认值、用户配置保留、重复装配、依赖/二进制完整性。新SYSTEM完整构建及干净用户配置首启启用验收待做，不能用已手动安装的盒子证明新镜像已预装成功。

开机自动播放：首次用户模板设置 `lookandfeel.startupaction=1`（Kodi 原生“播放电视节目”），不另写开机脚本。已有用户配置保留；本机同项已通过 Kodi API 设置并读回1。需先导入有效频道，重启后实际自动播放尚待验证。
