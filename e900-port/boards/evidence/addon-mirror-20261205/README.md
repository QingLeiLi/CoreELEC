# 普通Kodi镜像与CoreELEC IPTV离线安装

面向使用者的配置说明、镜像站说明页与回退方法已单独整理到[插件镜像与离线安装](../../../device-guides/E900V21C-GXLX2/交付与构建/07-插件镜像与离线安装.md)；本页保留当次研究与实机证据。

用户要求能切的仓库先切，随后说明代理不能供Kodi使用、下载失败并询问阿里云。

## 现机完成

旧仓库repository.xbmc.org9.9.0的info/checksum/datadir/artdir都指CoreELEC omega。用户失败包实际是CoreELEC Amlogic-ng/21.3/arm/pvr.iptvsimple21.11.0.1，不属于通用Kodi仓库，日志显示连续超时后invalid package，不能声称普通换源能修此包。

南大Omega索引HTTP200，但本轮addons.xml.gz.md5/.sha256和普通ZIP.sha256均404，查询?sha256返回ZIP原文；不能简单替换域名后保留CoreELEC动态校验API。阿里云常见xbmc/addons/omega的md5也404。实际可用同步目录为https://mirrors.aliyun.com/osmc/osmc/download/kodi/addons/omega/，索引md5返回9109e4d688b8836ee2b78ef0a1591ac4。

普通仓库改为repository.xbmc.org9.9.1（Aliyun mirror），info/datadir/artdir同一Omega目录，checksum为addons.xml.gz.md5并verify=md5；镜像无独立ZIP SHA256接口，按镜像仓库格式hashes=false，保留HTTPS默认TLS证书校验，不关闭Kodi全局校验设置。该仓库只供普通Kodi资源/脚本；不拿Android/OSMC专用二进制包替代CoreELEC包。

现机复制系统repository.xbmc.org到/storage/.kodi/addons并只替换addon.xml（原件备份/storage/.cache/e900-repository-backup-20261205）。UpdateLocalAddons后RPC确认9.9.1、新路径、enabled；UpdateAddonRepos后Addons33.repo实际记录9.9.1、md5=9109e4d688b8836ee2b78ef0a1591ac4、lastcheck2026-12-05 02:13:13，证明真实索引刷新而非只HEAD成功。repository.coreelec逐字节比较保持原件，仍官方Amlogic-ng/21.3/arm。

## 专用插件离线完成

电脑从CoreELEC同一官方仓库下载ZIP，经局域网送盒子；检查ZIP有效、addon ID/版本及ELF32 ARM(machine40)，完整ZIP另存packages缓存；不依赖盒子外网访问。部署目录事先检查，若已存在则保留previous备份，不覆盖用户userdata设置。实际API已启用以下四项：

- pvr.iptvsimple21.11.0.1
- inputstream.ffmpegdirect21.3.8.1
- inputstream.adaptive21.5.24.1
- inputstream.rtmp21.1.2.1

源URL/大小/SHA见同目录offline-manifest.json。原包和完整offline-addons.tar保留在项目根addon-offline-20261205/。系统不需要配置用户代理。CoreELEC包的?sha256接口本轮404，未伪称获得上游独立摘要；记录的是TLS官方下载所得本地摘要。

日志02:13:09 PVR Creating client/Create starting证实客户端已加载，随后M3U校验失败是尚未配置频道表，不是ZIP/ABI失败。尚未接入IPTV专网和播放频道，不能宣称电视业务验收通过。

## 源码与回退

config/repository.xbmc.org/addon.xml经decoder的image_overlay_files进入最终SYSTEM；无需新增image hook或重编Kodi/内核。check-osd-image-overlay检查真实CE复制后仓库ID/版本、同源info/datadir/artdir、正确MD5路径，并确保没有覆盖repository.coreelec。测试通过；新镜像首启仍待构建。IPTV四插件目前是现机安装/离线包，没有宣称已默认加入SYSTEM。

现机回退镜像覆盖：删除/移走/storage/.kodi/addons/repository.xbmc.org后UpdateLocalAddons；系统内置9.9.0仍在，或者恢复缓存原XML。不要改CoreELEC专用仓库。普通插件镜像刷新失败时从相同目录取日志，不把切普通源当作二进制插件通用加速。
