# DNS范围复核：纠正由单域名超时推导整体故障

2026-12-03，用户要求先查DNS。同boot84d46e6f/f718；只读网络测试，没有更换DNS、改resolv.conf、停Wi-Fi、重启/挂起或改固件。探针只短时放/run，无新增服务。

## 结论

**此前用example.com一个域名的UDP超时，扩大推导成整个DNS失效，不成立，现更正。** Mac与盒子相同症状只能证明该查询问题不是盒子独有，不能证明所有域名都坏。原始失败保留于todo-verification-20261203，以下新矩阵覆盖它的泛化结论。

- 当前nameserver192.168.31.1、两接口DHCP/原路由未变。Mac系统DNS也是192.168.31.1，另有既存127.0.0.1:7890 HTTP/HTTPS/SOCKS代理；没有更改代理设置。
- 盒子初始5域名×2服务器×2接口=20次UDP：16次有效NOERROR，仅example.com四组合超时。Mac同编码器10次查询中8次响应，同样仅example.com失败；系统dig独立确认百度/GitHub成功而example.com超时，排除仅自制编码器造成现象。
- 实际相关域名mirrors.kodi.tv、addons.coreelec.org、api.themoviedb.org、raw.githubusercontent.com，以及example.org/example.net：盒子两接口/两服务器24次全部获得有效NOERROR响应。**这只验证DNS响应，不保证答案真实可信或网站可连接。**
- 盒子系统getaddrinfo实际解析Kodi、CoreELEC、TMDB、NTP四项全部成功，避免只验证自制UDP工具。
- example.com UDP向路由器/223.5.5.5仍超时，但盒子eth0/wlan0通过223.5.5.5的TCP DNS均NOERROR、两条A记录、约16ms。Mac同TCP目标成功；路由器TCP53对全部抽样域名超时，不能当作example.com特异证据。1.1.1.1 UDP连百度也超时，此测试服务器的路径不可用，不用于判断所有DNS。
- 进一步查看实际A记录：TMDB在不同查询中出现不同IP（详见answer-records-box及加密AliDNS参考），单纯变化可能涉及调度，不能直接认定污染。没有可靠独立权威答案或完整TLS对照前不下DNS污染结论。明文与加密AliDNS都能返回响应，但响应存在不等于业务可用。

## 业务层对照

- 盒子curl访问https://mirrors.kodi.tv/addons/omega/addons.xml.gz：保持默认TLS校验，收到HTTP302，remote23.19.87.248。这证明本次DNS→TCP→TLS→HTTP已经走通到镜像重定向，不等于所有下载镜像/资源最终下载验收。
- api.themoviedb.org/3/configuration：盒子直连443超时，Mac直连也失败。没有API Key、没有关闭证书校验。该共享连通性问题仍待查，不能把DNS响应写成TMDB刮削已恢复。
- Cloudflare/Google DoH尝试未成功建立TLS，本轮没有把失败的参考用作答案真实性证据；Mac直连且固定AliDNS IP的HTTPS解析成功，保留响应原文。

## 停止与下一步

维持原DNS配置，**不为测试域名强制部署本地解析器、全局TCP DNS或修改固件**。目前没有证据要求给盒子换网关/DNS/网卡驱动。具体失败范围为example.com的UDP查询，以及TMDB业务连接；究竟在路由器、上游、DNS提供者或链路策略哪一处丢弃，还没有证据定位。实际插件/站点使用发生问题时，以其域名、解析答案和HTTPS结果定向对照，不能再用单个探测域名代表全部在线功能。
