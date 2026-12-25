# K70 Pro 双卡 NR-CA 2.3

适用本机 manet 的 Flyme Android 16 移植版。参照本地小米 OS3.0.9.0.WNMCNXM 电话框架。模块包名保持 dev.manet.unicomnr，以便覆盖旧版。当前已安装并启用，LSPosed 作用域只选电话服务 com.android.phone。

## 如何看结果

| 观察项 | 2.3 的处理 | 能说明什么 |
|---|---|---|
| 数据注册 PS raw=30 | 对应卡的 Android 注册类型转为 NR 20 并保留 CA=true | 小米侧报告 NR 聚合注册，单靠这项不点亮 5GA |
| 高通图标 qti=2 | 本卡蜂窝数据域已注册、NR 已连接、接入为 NR 或 LTE 时，向 Flyme 提供 5GA 状态并向 Android 提供 NR_ADVANCED | 对齐小米图标判断的主要条件。图标回调和载波调度可能不同步 |
| qti=1 或尚无有效图标 | 模块不再根据 RAT 30 单独判为高级网络，图标变化时通知 Android 重新计算 | 2.3 取消 2.2 启动时的临时判断。Android 仍保留系统本身的判断路径 |
| 主信道缺字段 | 只在同卡当前 CellIdentityNr 的单频段、频点、PCI 校验通过后补充对应用层发布的记录 | 本机看到 n78。没有更改原始 HAL 数据 |
| 聚合时两条信道均为 rat=0 | 本卡 NR 聚合已确认且有主辅记录时按条件推断类型，辅载波还须与主载波的数据上下文一致 | 推断的 NR 类型不等于读到了辅载波频段、频点或带宽 |

两个卡槽按各自的 Phone 和注册状态计算，未限制运营商。双联通实测，移动卡在当前位置没有获得同等的 5GA 验证。模块不切换默认流量卡。

## 本机测试

- 测试中临时切换卡 1 和卡 2 上网，两卡均完成小流量下载。恢复卡 2 后核对了默认订阅与实际数据订阅。12:13:59 系统还记录过一次默认卡从 2 切到 1，未确认发起方，随后已恢复。
- [2.0 事件](sim-test-v2.txt) 和 [2.2 事件](sim-test-v22.txt) 记录了两张卡各自的 RAT 30 和 qti=2，以及 qti=1 时退出高级显示的样本。[双卡状态栏](both-v22.png) 来自 2.2，不能证明双卡同时传输数据。早期 NSG 另有 n78 双载波各 100 MHz 的瞬时样本。
- [2.3 启动记录](events-23.txt) 中卡 1 报过 raw=30，已转为 NR 且 ca=true。[2.3 状态快照](sim-test-v23.txt) 记录了双卡普通 5G。已验证重启电话进程后加载。尚未在 2.3 完成整机冷启动和双卡完整的 5GA 进入、退出循环。
- 小米 MiRilHook 启动后在后台只读查询一次。双卡 feature 7（NR-CA）和 20（5GA）均返回 1，feature 29（4CC）均无有效应答。无法据此确认 Flyme 的开关能写入小米基带。
- HAL 的下行带宽曾为 0，小米数据查询出现 65535，均按未知处理。没有补造辅载波参数、带宽或 3CC/4CC。没有写基带固件、NV 或 EFS，也没有替换未确认语义的 LTE、VoNR、锁频、卫星及其他私有命令。

## 复查与回退

1. 在此目录运行 python check.py。需要 ADB 连接本机，读取 LSPosed 日志需要现有的 root 授权。脚本只读取信息，不切换卡槽或主动下载。上半部分是当前快照，下半部分为按类别去重的最近事件，时间可能不同。
2. 对照同一卡的 PS、decision、Flyme5GA 和 Android。要判断某一时刻究竟有几路载波在传输，请在相同时间查看 NSG 的主辅载波及其下行速率。
3. 回退时在 LSPosed 禁用“K70 Pro 双卡 NR-CA”，空闲时重启手机，可再卸载模块。旧版保存在本机 v1.1 子目录，不能直接覆盖降级。无需刷写任何基带分区。

## 构建与校验

安装包 Manet-Dual-NR.apk 的 SHA-256 为 32d8c5eb127bcdd48760966737ea9175a8161b925629b6d1bf4eb8b4af528a10，和实机安装文件一致。

本机运行 javac -d build/test Rules.java TestRules.java 后执行 java -cp build/test dev.manet.unicomnr.TestRules，通过 179 项规则断言。规则测试不能代替实网测试。

build.py 使用本地 JDK、Android 构建工具、framework-res.apk 和经过哈希校验的原厂 xiaomi-telephony-common、qcrilhook、qti-telephony-utils 三个库。APK 已包含所需的库代码。源码归档不含这些依赖和签名密钥，在新环境构建须配置路径并提供对应文件。新签名无法直接覆盖现有安装。
