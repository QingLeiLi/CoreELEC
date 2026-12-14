# 中文默认值、IPTV 预装与本机导入

## 本机实际完成

2026-12-05，同 boot 90c5eb80-56b7-412f-8152-e2af97d974a2，用户确认重启 Kodi 后菜单恢复；本轮随后恢复中文并导入频道，未重启盒子、未改显示模式/过扫描校准。

中文资源 resource.language.zh_cn 11.0.105 原已安装并启用；实际用户设置却是 en_gb / Default，故这次不是语言包消失。通过 Kodi Settings.SetSettingValue 设置 zh_cn / Arial，RPC 再读回一致。未能证明此前哪一步改回英文。

原 IPTV Simple 实例 M3U/EPG 路径为空。已将 IPTV-Sniffer-Web 原版解析产物上传 `/storage/iptv/channels.m3u`、`epg.xml`；经用户明确授权，短暂停用插件，备份实例 XML 后改为本地路径（PathType=0），立即重新启用。PVR.GetChannels 返回 total=181，含 CCTV-1高清等，确认已导入，不等于全部频道实播验收。

实例 `/storage/.kodi/userdata/addon_data/pvr.iptvsimple/instance-settings-1.xml`，备份同目录 `instance-settings-1.xml.before-iptv-20261205`。回看、时移保持未开启；EPG 仅抓包内两个频道的历史样本，不是完整实时节目单。菜单“电视 → 频道”查看列表。组播路由实测指向 eth0、源192.168.1.5，Wi-Fi用于家庭网络管理。

## 后续构建保证及边界

使用 decoder/image 构建，install-patches.py 的 image_overlay_files 调用 language-image.py.overlay；最终 SquashFS 前同一 helper prepare 登记中文和 IPTV，设置首次用户模板。新增四个原样官方 CoreELEC 21.3 Amlogic-ng ARM32 包，含 IPTV Simple 的全部非Kodi必需依赖。包来源/摘要/ABI详见[固件资源说明](../vendor/kodi/README.md)。

首次默认简体中文、Arial、上海时区、北京12小时制。已有 `/storage` 用户语言、过扫描、插件实例均保留；固件更新不强制覆盖用户偏好。固件不内置运营商频道文件或认证信息；家用订阅地址的默认实例见下节。

主机检查：真实最终镜像 hook 重复执行、默认值与已有配置保留、所有四插件登记、ARM32 ELF及依赖闭包、篡改二进制拒绝均通过。这里只是装配检查；新 image 完整构建、干净首启插件可见且启用、菜单中文及导入实播仍待验收。本机运行的是12月4日旧构建加运行时安装，不将其写作新固件验收成功。

## 飞牛局域网订阅

E900V21C 的 decoder 镜像扩展在 Kodi 启动前为尚无 IPTV Simple 实例、也无旧版 IPTV 设置的主用户目录写入默认实例，使用 `http://192.168.31.21:8787/playlist-rtp2httpd.m3u`。地址统一定义在 `e900-port/config/e900-iptv-simple-default.xml`。该订阅只提供原始直播组播地址，飞牛提供列表，E900 的有线 IPTV 网口负责接收节目。首次使用需要 E900 能访问飞牛并连上 IPTV 网段。当前未设置 EPG 地址。

镜像扩展不等待网络、既有实例不覆盖，没有改动 IPTV Simple 插件二进制。已有盒子改订阅时通过实例设置调整。本次现机启用同一地址，保留原 XML 备份；新镜像的干净首启仍单独验收。

## 开机自动播放

用户选择自动播放，实机 API 确认 `lookandfeel.startupaction` 的选项1为“播放电视节目”，已设置且读回1；首启模板同步设置同项。使用Kodi原生机制，不加后台脚本或强制循环。导入有效频道后生效；本轮未重启验收开机播放，也未为写入观看记录而自动播放测试频道。

## HDMI 视频校准预设

E900V21C 的 decoder 镜像另带一份视频校准扩展，配置文件为 [e900-hdmi-calibration.json](../config/e900-hdmi-calibration.json)。从现机保存的设置分别抽取 1080p50 和 1080p60 校准。50 Hz 的边界为左 33、上 23、右 1878、下 1058，字幕线 1042。60 Hz 的边界为左 31、上 22、右 1887、下 1058，字幕线 1034。两组像素宽高比均为 1.0。

Kodi 启动前读取 HDMI 正连接的 EDID，按完整 EDID 的 SHA-256 匹配 `KOA TV_MONITOR`，然后只补尚未配置的对应刷新率校准。已有的手工校准继续由 Kodi 管理。换显示器后再次启动 Kodi 时，扩展会移除它自己写入且未被改动的校准。运行中的 HDMI 热插拔不触发配置文件改写；如果显示器在本次 Kodi 启动后才接上，下次启动才能按它的 EDID 匹配。

现机原设置不需要重新写入。预设是镜像扩展，没有修改 Kodi 或内核；完整新镜像的干净启动和实际画面待验。

## 本地生成可直接恢复 Wi-Fi 和蓝牙的私有镜像

云端先照常构建通用 `decoder / image`。在自己的电脑上，将产物里的 USB 镜像、配套 JSON 和本机的私有备份一起交给本地工具。需要 e2fsprogs 的 `debugfs`，可用 `--debugfs` 指定完整路径。

```sh
python3 e900-port/scripts/prepare-private-usb.py \
  --image 'CoreELEC-E900V21C-USB-TEST.img.gz' \
  --metadata 'CoreELEC-E900V21C-USB-TEST.img.gz.json' \
  --preset '/私有路径/E900V21C-wifi-bluetooth.tar.gz' \
  --output '/私有路径/CoreELEC-E900V21C-PRIVATE.img.gz'
```

把生成的私有镜像完整写入 U 盘。它的 STORAGE 分区已经带上同一台 E900 的 ConnMan 无线配置和 BlueZ 配对文件，并预设 ConnMan 启用 Wi-Fi，系统首次启动即可读取，无需打开电视输入 Wi-Fi 密码或重新配对。普通的 KERNEL/SYSTEM 原地更新会继续保留原盘上的配置；私有镜像用于完整写盘。U 盘引导分区、STORAGE 的标签、UUID 和 resize 标记复用原构建。

AML 的本地打包器 `build-aml-image.py` 可在完整参数命令后追加 `--private-radio /私有路径/备份.tar.gz`，将配置灌入新建的 `data.PARTITION`。AML 完整线刷资格遵循其自身验收状态；不能用这一步的离线读回代替 USB Burning Tool 和冷启动验证。

私有镜像包含 Wi-Fi 密码和蓝牙配对密钥，留在本机，不推送 GitHub、上传构建产物或给其他设备分发。蓝牙配对依赖原适配器身份；这份备份的 Wi-Fi 配置也使用原无线设备标识。普通云构建无需持有备份。
