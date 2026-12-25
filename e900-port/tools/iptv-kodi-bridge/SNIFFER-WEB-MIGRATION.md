# IPTV-Sniffer-Web原版离线迁移核验（2026-12-05）

## 实际完成

固定上游版本 `4e03739c4c4676f80aa925e4d4cf945f3a6f02fc`（1.4.2）。源码保存在：

`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/IPTV-Sniffer-Web-upstream/IPTV-Sniffer-Web-4e03739c4c4676f80aa925e4d4cf945f3a6f02fc`

没有修改其源码。`sniffer-web-pin.json`固定下载归档SHA256及Python源码哈希。上游根目录未发现LICENSE，本项目只提供自行编写的调用脚本与来源/哈希，不把第三方源码再许可或打包分发；后续对外发布衍生补丁前需要核实上游许可。

原版 `inspect_pcap`、`StbDiscoveryService.import_capture/analyze_archive`、`ChannelStore`、`OperatorChannelStore`、`ExportService.source_subscription_m3u` 已直接对用户143MiB抓包运行。未启动Flask/Docker/UI，不调用活动认证或媒体探测；执行期间socket.socket与subprocess.Popen均禁止，防止意外修改接口/联网。

| 检查 | 实测 |
|---|---|
| 抓包预检 | 124043包，未报warnings，认证/频道/时移特征存在 |
| 原版频道发现 | 181条，channel ID+组播IP+端口集合与先前dpkt独立结果完全一致 |
| 时移字段 | 137条time_shift=true、65条backtv_url非空；不是回看成功数 |
| 原版导出 | 181条原始组播M3U；保持频道ID与已有XMLTV对应 |
| 认证 | 通用CTC提取器得到部分身份/Token字段；专用HWCU提取器为空，UIOS session为空 |
| 回看/搜索 | 原版未实现本样本get_playurl.jsp专用取链/会话解析；未发现本平台影视关键词搜索适配 |
| 硬件/网络 | 没有访问盒子、没有播放、没有修改MAC/IP/路由、没有启动认证刷新 |

## 可复用运行方式

`sniffer_web_offline.py`只调用固定上游服务层，不复制维护另一份解析器。需要Python3.10+；这条离线调用链仅用上游和标准库，不要求Flask/Docker或dpkt。

```sh
python3 sniffer_web_offline.py \
  --source /path/to/IPTV-Sniffer-Web-fixed-source \
  --capture /path/to/iptv.pcapng \
  --stb-ip 192.168.1.6 \
  --destination /path/to/new-sniffer-instance \
  --epg-file /path/to/existing/epg.xml \
  --compare-channels /path/to/existing/private/channels.json
```

最后两个参数可省略。destination必须为新目录，旧实例不覆盖；失败清除本次stage。先校验固定源码，再导入原生归档、生成原生data状态和静态M3U；保持catchup_enabled/auto_refresh/use_epg/use_logo关闭，避免未经核验就发起刷新。EPG文件只是保留旧工具已解析的206条/两个频道XMLTV，不宣称上游已抓全EPG。

本机已生成：

`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/sniffer-web-instance-20261205/`

- `data/channels.json`、`operator_channels.json`：原版store生成；可供该固定版本使用。
- `data/stb-captures/`：历史导入副本已移除，已核对与 `~/Downloads/iptv.pcapng` 逐字节一致。需要在 UI 重新导入时用原文件。
- `data/e900-discovery-private.json`：完整离线发现结果，含身份/认证资料；不公开、不直接当作正确认证profile。
- `data/settings.json`：保持活动回看与自动刷新关闭，未冒填DES或UIOS密钥。
- `output/channels.m3u`：原版ExportService导出的181频道直接组播列表。
- `output/epg.xml`：保留先前已验证的部分XMLTV。
- `migration-report.json`：脱敏计数、兼容性缺口与未验边界。

源代码/配置已经准备好，**完整Web后台尚未安装启动**。需要启动时在Linux/NAS按上游requirements或Dockerfile安装运行依赖，并挂载本实例data/output；host网络和IPTV网口的实际接入还需另验。镜像抓包网口不保证能主动请求上游，不能仅凭离线导入宣布回看可播放。

固定订阅`/playlist.m3u`走上游/live代理，还需要订阅选择和rtp2httpd链路；未运行这些服务时不要把它当现成可用Kodi链接。当前可直接用output两个本地文件，或原有轻量文件服务；这只是静态交付，不继续扩写独立管理后台。

## 本机回看接口的具体缺口与下一适配边界

实际抓到的是：

1. `POST /iptvepg/function/MediaService/get_playurl.jsp;jsessionid=…`，空body，参数位于query。
2. 回看`ContentType=lookback`、`ProtocolType=1`；ContentID与对应schedule条目的 **code/externalcode** 相等。不是直播channelID；不允许直接把频道ID塞进回看请求。
3. 点播两次`ContentType=vod`、`ProtocolType=34`，与回看参数不能混用。
4. 服务响应是**JSON数组**，元素含`PlayUrl`和字符串`Result="0"`；不能按字典根节点或仅HTTP200判断成功。
5. 回看地址先RTSP重定向，随后完成DESCRIBE/SETUP/PLAY，PLAY实际带`Range: npt=0.00-`，本次不是把绝对时刻直接传RTSP Range。不要沿用UIOS的UTC/playseek映射假定。
6. 本轮取链未携带Cookie header；会话体现在路径jsessionid与query UserToken。复制时保留私有原值，禁止公开URL；是否需要其他头及生命周期仍需验证。

上游的UIOS extractor仅匹配`/EPG/jsp/getPlayURL4UIOS.jsp`并要求Authorization；HWCU刷新匹配另一组/EDS、/EPG/jsp登录页，不能为本样本套其中一个profile。通用解析器提取到Token不等于已经拥有正确的持续取链能力。

下一阶段只补**本平台回看薄适配**：新增独立session类型/600存储→从原版重组流提取本路径→按channel与时间找到节目code→现有有效会话取链→校验Result/PlayUrl→接原版RTSP代理和固定/catchup输出。用合成样本验证参数/过期失败/重定向，真实样本只离线提取；未经实际鉴权和首帧验证不启用catchup。会话失效时明确要求有效登录资料，不擅自复用其他终端或猜密钥。

影视搜索单独处理：/idp/search现有请求是资源分类/筛选参数，尚未证明有用户关键词。先追前端实际请求或源码，不能把频道名搜索、EPG搜索当运营商电影点播搜索。VIP仍按账号服务端权益，不因迁移而改变。
