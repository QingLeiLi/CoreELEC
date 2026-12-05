# 北京联通抓包 → Kodi 频道与节目单

**后续优先复用IPTV-Sniffer-Web；本工具保留作离线对照，暂停扩写独立后台。** 已完成原版服务层实样本导入及181频道等价对照，见[迁移记录与可复用调用](SNIFFER-WEB-MIGRATION.md)。

独立运行，不改变CoreELEC固件、不重启盒子。输入原运营商盒子的Ethernet PCAP/PCAPNG，输出IPTV Simple可导入的组播M3U和XMLTV。当前适配本机实际ServiceAuth频道JSON及 `/schedules/<channel>_<date>.json`，不把不同地区/平台混成UIOS。

## 开源依赖及复用边界

- 抓包、Ethernet/VLAN、IPv4/TCP和HTTP/chunked解析复用 **dpkt 1.9.8（BSD）**，不重新实现PCAPNG格式。依赖固定版本与官方wheel SHA256，纯Python。
- Kodi端直接使用已安装的 **pvr.iptvsimple**；无需另写播放器、改内核或装本工具到盒子。
- 参考北京联通社区工具的“认证发现→频道→M3U/EPG”流程，但本轮抓包使用ServiceAuth/get_playurl.jsp，不是zzzz0317工具的channelAcquire接口，也不是IPTV-Sniffer-Web所述UIOS接口。没有复制它们的源码，不能声称直接适配它们全部功能。
- 自有代码仅补充TCP范围重组、当前平台JSON映射、Kodi输出与受限文件服务。代码许可见LICENSE；依赖保持各自许可。

## 安装与重复导出

需要Python3.10+，在此目录运行：

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python bridge.py export /path/to/iptv.pcapng --output /path/to/iptv-kodi-output
.venv/bin/python -m unittest -v test_bridge
```

导出完全离线，不使用捕获Token发请求、不进行认证重放或订购。第一次安装需联网；之后输入新抓包重复运行即可更新产物。成功才替换单个输出文件；无频道表报错并保留此前产物，多个文件不是跨文件原子事务。

本机已安装的可复用环境：`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/iptv-kodi-bridge-venv/bin/python`。本机结果目录：`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/iptv-kodi-output/`，无需重新解析原始抓包才能使用已有结果。

## 产物

| 文件 | 用途 |
|---|---|
| channels.m3u | 频道ID、中文名、频道号、分类和实际抓到的组播地址；可直接导入Kodi |
| epg.xml | 同一channel ID关联的XMLTV；先输出抓包中实际出现的节目，不虚构没抓到的频道节目 |
| report.json | 捕获/频道/EPG计数与脱敏接口清单；不是全频道播放验收 |
| private/channels.json | 原始频道字段和地址，可能含签名；不提供HTTP访问 |
| private/session.json | 捕获到的会话响应及相关认证/取链请求，含敏感凭据；仅本地600 |
| private/responses.json | 已解码JSON响应，供后续离线扩展适配，不用反复重抓 |
| private/epg-template.json | 从实际请求提取的节目单origin与路径模板，不猜服务器 |

目录700、文件600；产物不进入Git。`report.json`只记录URL路径和查询参数名，不记录参数值；会话路径参数脱敏。不要把private目录作为普通静态网站根目录。

频道处理：只接收实际组播地址；igmp://转换为Kodi的rtp://，**不将239.2自行替换成239.3**，原端口不变。channelPurchased明确false的条目不导出；true只代表抓包当时服务端字段，不保证未来权益。时移标志只保存，不因标志存在就声称回看可用。

## Kodi两种使用方式

### A. 文件复制到盒子（简单，无常驻后台）

用SCP/SFTP把两个文件放到例如 `/storage/iptv/`。在Kodi → 插件 → 我的插件 → PVR客户端 → IPTV Simple Client → 配置/实例设置：

- M3U位置选本地路径，指定 `/storage/iptv/channels.m3u`。
- EPG/XMLTV位置选本地路径，指定 `/storage/iptv/epg.xml`。
- 保存后重新载入PVR客户端/频道；某些现有列表缓存需要清理或重启Kodi。

直播网络必须仍能从IPTV接口接收组播；在普通家庭Wi-Fi上只有M3U文件不等于有组播路由。此工具不更改网关、VLAN或替你搭建组播代理。当前盒子有线接IPTV、Wi-Fi管理的接法可保持。

### B. NAS/Linux/Mac提供两个固定订阅地址

```sh
.venv/bin/python bridge.py serve \
  --output /path/to/iptv-kodi-output \
  --bind 0.0.0.0 --port 8788
```

Kodi选择远程地址：

- M3U：`http://后台局域网IP:8788/channels.m3u`
- EPG：`http://后台局域网IP:8788/epg.xml`

分别显式填写这两个URL，不依赖播放器推断M3U头里的相对EPG路径。默认仅绑定127.0.0.1；需要局域网访问时显式传上述bind。服务只提供这两个文件，无目录列表，不提供private、report、任意路径或符号链接。它只是列表/EPG订阅服务，**不是媒体代理**，不改变直播组播传输。无需在CoreELEC上运行Docker。服务没有用户认证，应只绑定/开放家庭可信局域网。

## 从运营商接口补齐EPG（显式联网选项）

后台机器需要能够路由到抓包中的EPG服务器，不是只接镜像口就能主动请求。先完成离线导出，然后：

```sh
.venv/bin/python bridge.py refresh-epg --output /path/to/iptv-kodi-output --days 1
# 最多回补7天，向前最多3天；会按频道串行请求，非高频扫描。
.venv/bin/python bridge.py refresh-epg --output /path/to/iptv-kodi-output --days 2 --past-days 7
```

仅向捕获确认的服务器和既有schedule模板发GET；不继承系统代理、不跟随重定向、不自动登录/付费。拒绝未知schema、无节目或超大响应；全部失败保留旧EPG，部分失败保留旧行并在epg-refresh-report.json标partial。无认证EPG是否可访问仍需在实际线路验证；HTTP200不等同JSON/业务成功。手动刷新成功后再自行配置定时任务，避免未验接口长期空跑。

## 当前尚不输出的功能

- **回看**：已捕获get_playurl.jsp和TVOD RTSP链路，但签名/会话续期、业务鉴权、Kodi回看时间映射尚未验证。因此M3U没有catchup属性，不直接把短期签名地址塞进永久列表。后续优先接入已有IPTV-Sniffer-Web/rtp2httpd适配，再补本平台的薄接口层。
- **影视搜索/点播**：保留实际JSON及请求。资源筛选/idp/search不自动等于关键词搜索。当前不生成未经验证的点播列表、不接收费或订购接口。
- 不刷新原运营商盒子登录Token，不实现终端认证加密、不绕过会员或DRM；原始身份字段只保存在private。

## 解析限制与排错

只支持Ethernet的IPv4/TCP业务消息，非Ethernet链路报错；IPv6、IP分片TCP、TLS加密内容不解析。pcapng混合链路类型不保证支持。TCP重组去重、处理乱序/重叠、SYN区分四元组重用、缺口拆段，单向flow32MiB、HTTP body16MiB上限；超限记录告警。存在缺口/截断会跳过不完整消息，不能把“还能导出频道”视为抓包完整或网络零丢包。

HTTP复用Content-Length/chunked解析，支持gzip/deflate JSON；不接受无法确定完整性的close-delimited响应。EPG支持当前日期格式、父channel.code、空programname回落title和上海时区；未知格式不会制造节目。生成的XMLTV只是抓包中真实存在的频道/日期覆盖范围，完整节目单应经接口刷新验证。

## 上游出处

- https://github.com/kbandla/dpkt （dpkt项目）
- https://pypi.org/project/dpkt/1.9.8/ （实际依赖发行包，wheel SHA256写入requirements）
- https://github.com/kodi-pvr/pvr.iptvsimple/tree/Omega （Kodi M3U/XMLTV消费者）
- https://github.com/zzzz0317/beijing-unicom-iptv-playlist-sniffer （北京联通channelAcquire抓取参考；AGPL-3.0）
- https://github.com/friskit-china/beijing-unicom-iptv-tweaker （旧北京联通接口导出参考；MIT）
- https://github.com/roninriddle/IPTV-Sniffer-Web （UIOS抓包/回看平台参考，未将其代码引入）
- https://github.com/stackia/rtp2httpd （后续媒体代理候选；GPL-2.0）
