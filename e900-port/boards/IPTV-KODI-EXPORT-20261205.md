# 运营商抓包到Kodi产物（2026-12-05）

输入用户授权的 `/Users/lql/Downloads/iptv.pcapng`，离线解析，不访问盒子、不使用捕获Token发请求、不订购付费内容。

新增独立工具 [iptv-kodi-bridge](../tools/iptv-kodi-bridge/README.md)，依赖开源dpkt1.9.8，官方wheel SHA256锁定；PCAPNG/Ethernet/IPv4/TCP/HTTP解析使用该库，当前ServiceAuth/EPG JSON映射为独立适配层。没有复制AGPL社区代码，不把现有UIOS支持冒称本机接口直接可用。

真实抓包已运行：181个频道、181个M3U条目；当前返回channelPurchased全部true，代表捕获时字段而非永久会员认证。206条去重节目，实际只覆盖两个频道。导出XMLTV可解析、节目关联频道ID有效。尚未在Kodi全频道实播，不能把结构输出当播放验收。

7项合成回归通过：gzip/chunked/消息边界/截断、TCP乱序/重叠/重复/缺口和SYN四元组重用、父channel.code与上海时区/空programname回落title、未购买/无组播过滤、不猜换网段、凭据脱敏/文件权限、EPG接口全失败保留旧结果/部分失败合并。服务器仅提供M3U/XMLTV固定路径，未在设备部署或常驻启动。refresh-epg需实际可达运营商网络后显式执行；当前真实网络刷新未验，仅mock测试。

本地交付：`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/iptv-kodi-output/`。

- kodi-import.zip只含channels.m3u、epg.xml、导入说明，不含private凭据。
- iptv-kodi-bridge-source.zip含源码/说明/测试及开源dpkt离线wheel。
- private目录仅本地700/600保存原频道、认证会话、JSON响应和已捕获EPG模板，不加入Git、不通过HTTP提供。
- artifacts.json记录导出产物SHA256。

真实回看链路为get_playurl.jsp/TVOD RTSP，尚未验证续期/业务鉴权/时间映射，因此本版**不输出catchup属性或过期签名链接**。影视关键词搜索和点播播放也未验；资料已保留，不用反复抓相同包。下一阶段优先确认开源代理对该平台支持后补薄适配，不在CoreELEC小盒子承担重型服务。

该工具不改变固件/内核CPU分发或正在构建的版本，不需重新构建固件。Kodi导入两个文件即可显示频道与现有部分EPG，组播网络仍须可达。
