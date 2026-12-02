# 当前空闲全黑现场（2026-12-02）

Boot e9b62abb-c88c-49ea-a047-bf2d0aa3eb15，eMMC685；本boot未执行PM。用户称遥控无效、全黑。

1. SSH/网络服务正常，BTfault=N。当前Kodi3894正在运行且TCP9090响应；8080未监听并不是Kodi失去响应。初次进程3800开机约21秒SIGSEGV，回溯top getenv/Python并发初始化；自动重启3894成功，不能将该早期崩溃直接认定为现时黑屏根因。
2. 初始RPC确实ScreenSaverActive=true/DPMS=false，无视频。经Input.Left一次后收到GUI.OnScreensaverDeactivated且再次RPCfalse；用户仍确认全黑。因此当前故障不能只归因dim屏保。
3. Kodi TakeScreenshot生成完整1920x1080首次设置向导（kodi-render.png，已实际查看）。这仅是GLES渲染截图，不是OSD/VPP/HDMI输出回采。
4. OSD完成100123→100183/1s，lost/recovery均0。启动4.005s的OSD replay status2，启动补偿12.977s already-completing。不同于此前CH3触发缺失/完成0故障，不叠加同类重置。
5. 固定OSD/RDMA读取见osd-hdmi.json，AUTO014001e0；源/目的1920x1080、OSD启用/alpha100、VPP_MISC100010b0。HDMI HPD1/AVMUTE0/HDCP off/VIC16/YUV444/12bit/SDR；phy show空不等于关闭。仅配置/完成证据，不能证明有效像素到达电视。
6. 11/29曾有接收端锁黑，换其它盒子也黑，重启电视恢复；同时正常/黑boot也曾有同样12bit初始化，不能只凭本次数值认定色深错误。当前端点是否同一台/同状态尚未确认。下一优先独立重启显示器、盒子保持本boot，对照终端状态，不先重启盒子/改寄存器/改色深。遥控IR是否有实际事件尚未复测，映射已加载不等于收到按键。

现场已保存完整日志和首启crash；未重启/休眠，未切HDMI模式、写寄存器或改持久设置。只执行一次RPC Left和一次应用截图。下一仍需用户反馈画面，未进行新WOL。
