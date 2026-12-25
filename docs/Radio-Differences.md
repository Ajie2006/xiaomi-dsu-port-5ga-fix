# K70 Pro 小米基带与 Flyme 电话框架差异

对照机型为 manet，原厂镜像 OS3.0.9.0.WNMCNXM，移植系统为魅族 21 Pro 的 Flyme Android 16。实机卡槽 1 为移动 46000，卡槽 2 为联通 46001。当前模块为 Manet-Unicom-NRCA 1.1。

## 已核实的注册与显示差异

| 位置 | 原厂对应逻辑 | 移植后观测与影响 | 模块 1.1 |
|---|---|---|---|
| 数据注册的 RAT | ServiceState 识别 30 为 NR_CA | 联通数据域实报 30，未适配时转成 UNKNOWN。普通 NR 20 正常。同期语音域为 NR | 只修卡槽 2、46001、已注册的蜂窝数据域，且需要原转换为 0 |
| 注册记录的 CA 标志 | NetworkRegistrationInfo.setAccessNetworkTechnology 把 30 转成 20 并设置聚合标志 | Flyme 仅有 19 → LTE 的聚合处理，缺少 30 分支 | 设为 NR 和 isUsingCarrierAggregation=true，保留原始无线电日志 |
| 高通图标通知 | HyperNetworkTypeManagerImplExt 收到本卡成功回调且 NrIconType=2，设置 mNrAdvanceType=1。该分支能返回 5 即 NR_ADVANCED | Flyme 收到过 1 和 2，isNrIconTypeValid 接受二者，另用魅族 CA 状态判断图标。系统可同时显示 overrideNetwork=NONE 和 5GA | 没有复刻原厂图标路径。用 RAT 30 及 NR 已连接等条件设置 Flyme 状态 |
| 魅族辅小区通知 | 小米有自己的上报方式 | 魅族期望私有通知 102。抽样 mNr5GNumScell 始终为 0，原逻辑不能触发。计数至少 3 直接通过，至少 2 时另查联通或电信的卡和网络及 n78。该私有计数的口径未验证，不能直接换算为 CC 数 | 绕开该计数，没有补发通知或伪造小区 |
| 状态栏 | 原厂高级网络类型和 CA 注册是不同输入 | Flyme 的 getNrCaState 还要求 nrState=3，SystemUI 据此选 FIVE_G_CA 或 FIVE_G_BASIC | 保留 Flyme 的渲染，状态取决于注册更新，并不逐秒刷新辅载波吞吐 |
| 物理信道网络类型 | 两套 NetworkIndication.currentPhysicalChannelConfigs 都调用 RAT 转换函数 | 聚合时两条信道在 Flyme 变为 UNKNOWN。没有截获转换前每条信道的原始值，不能断定每条都是 30 | 未覆盖 |
| 频段、带宽、频点、PCI | 两套信道处理方法都从各字段单独读取 | 物理信道记录出现 band=0、上下行带宽和信道号为 0、PCI=0、频率范围 UNKNOWN。注册信息仍有 n78 和信道 633984。移动卡同样出现部分零值。没有原厂同地点运行日志，尚不能归因于移植 | 未覆盖，不能从 30 推出这些值 |
| 实时调度 | NR_CA 注册值没有给出每个载波的流量 | NSG 实测从单载波到双载波再回到单载波。期间状态栏一直显示 5GA | 只反映最近注册判断，不能证明持续聚合或 3CC、4CC |

## 具体证据

- 重启后 11:43:32 模块 1.1 加载，11:43:33 挂接 Flyme，11:44:30 联通 RAT 30 映射打开，11:49:56 普通 NR 时关闭。再次开机后，11:53:46 模块加载，11:54:04 映射开启。11:55:02 联通数据域为 NR、Flyme CA 为 true，但系统 overrideNetwork 仍为 NONE，两条物理信道类型均为 UNKNOWN。
- [11:48:14 的 NSG 矩阵](nsg-7.png) 仅显示主载波。[11:48:32](cur-matrix.png) 主辅均为 n78 100 MHz，频点 633984 和 627264，物理层下行分别 368.39 和 22.33 Mbps。[11:48:37](matrix-second.png) 辅载波频点栏已空。支持当时确有 2CC，不能从中推出套餐能力或峰值速度。
- [RAT 反汇编](rat.txt) · [小米注册处理](nri-mi.txt) · [Flyme 注册处理](nri.txt) · [小米图标回调](hyper.txt) · [魅族图标回调](mzicon.txt) · [魅族 CA 判定](mz.txt) · [SystemUI](flyicon.txt) · [物理信道处理，先 Flyme 后小米](physical.txt) · [模块源码](Bridge.java)。

## 控制命令和其他异常

- Flyme 设置项 mz_nr_ca_enable=1，能看到向魅族私有接口发起请求。小米 FiveGManager 分开查询 NR 聚合、5GA、5GA 4CC，并有 MiRilHook 新旧实现。命令号分属不同协议，不能直接替换。没有验证开关是否传到基带，也没有读写 NV、EFS 或调整开关。[原厂 FiveGManager](five.txt)
- 4G 增强显示也有分歧。小米有 FOUR_POINT_FIVEG 通知及 LTE 增强类型查询，魅族有自己的 LTE CA 通知 101。没有 LTE 实测，不能判定 4G+ 失效。
- RILC 提示 Unsupported unsolicited response code 1028。两边的 1028 都是 RIL_UNSOL_OEM_HOOK_RAW，缺少实际载荷，无法关联到某一个 CA 事件。MzSST 未处理的 502 是魅族内部 EVENT_MZ_GET_SIGNAL_STRENGTH，和 CA 事件 512 不同。另见 Unsupported band type 0，与物理信道的零值一同出现。
- 旧移植记录另有两个魅族同步调用 qcRilSet5GMode 和 qcRilGetIccIdForPhone 为解决读卡卡死而做过补丁。它们属于控制或查询兼容性，不属于基带主动上报。当前模块不涉及这两个调用。

## 网络类型编号全表

仅列两套 framework.jar 的 ServiceState 中 RIL_RADIO_TECHNOLOGY 常量。0 至 20 的定义相同。101 没有在本次日志出现，常量存在不能说明硬件支持卫星通信。

| RIL 编号 | 小米 | Flyme |
|---:|---|---|
| 0 | UNKNOWN | UNKNOWN |
| 1 | GPRS | GPRS |
| 2 | EDGE | EDGE |
| 3 | UMTS | UMTS |
| 4 | IS95A | IS95A |
| 5 | IS95B | IS95B |
| 6 | 1xRTT | 1xRTT |
| 7 | EVDO_0 | EVDO_0 |
| 8 | EVDO_A | EVDO_A |
| 9 | HSDPA | HSDPA |
| 10 | HSUPA | HSUPA |
| 11 | HSPA | HSPA |
| 12 | EVDO_B | EVDO_B |
| 13 | EHRPD | EHRPD |
| 14 | LTE | LTE |
| 15 | HSPAP | HSPAP |
| 16 | GSM | GSM |
| 17 | TD_SCDMA | TD_SCDMA |
| 18 | IWLAN | IWLAN |
| 19 | LTE_CA | LTE_CA |
| 20 | NR | NR |
| 30 | NR_CA | 缺失 |
| 101 | NTN | 缺失 |

## 魅族私有事件和请求清单

下面是 MzOemHookUnsolEvent 与 QtiRilInterface 两个类定义的魅族私有项目。只证明接口存在。通知与请求各用一套编号，相同数字可能有不同含义，不能据此认定功能全坏。

| 方向 | 编号 | 字段 |
|---|---:|---|
| 通知 | 101 | `MZ_LTE_CA_INFO_CHANGED_OEM_HOOK_INDICATION` |
| 请求 | 101 | `MZ_VONR_OEM_HOOK_REQUEST` |
| 请求 | 102 | `MZ_BWP_OEM_HOOK_REQUEST` |
| 通知 | 102 | `MZ_NR5G_NUM_SCELL_CHANGED_OEM_HOOK_INDICATION` |
| 请求 | 103 | `MZ_TX_RX_OEM_HOOK_REQUEST` |
| 请求 | 104 | `MZ_CELL_LOCK_5G_OEM_HOOK_REQUEST` |
| 请求 | 105 | `MZ_CELL_LOCK_OEM_HOOK_REQUEST` |
| 请求 | 106 | `MZ_EMM_STATE_OEM_HOOK_REQUEST` |
| 请求 | 107 | `MZ_SEND_COMMAND_OEM_HOOK_REQUEST` |
| 请求 | 108 | `MZ_BAND_WIDTH_OEM_HOOK_REQUEST` |
| 请求 | 109 | `MZ_SCS_INFO_OEM_HOOK_REQUEST` |
| 请求 | 110 | `MZ_NR_RRC_STATE_OEM_HOOK_REQUEST` |
| 请求 | 111 | `MZ_GET_ICCID_OEM_HOOK_REQUEST` |
| 请求 | 112 | `MZ_ACCURATE_LTE_CA_INFO_OEM_HOOK_REQUEST` |
| 请求 | 113 | `MZ_FORCE_NETWORK_SCAN_OEM_HOOK_REQUEST` |
| 请求 | 114 | `MZ_SET_ANT_LOCK_OEM_HOOK_REQUEST` |
| 请求 | 115 | `MZ_GET_ANT_LOCK_OEM_HOOK_REQUEST` |
| 请求 | 116 | `MZ_SET_L2NR_OEM_HOOK_REQUEST` |
| 请求 | 117 | `MZ_LTE_R17_CONTROL_OEM_HOOK_REQUEST` |
| 请求 | 118 | `MZ_NRCA_ENABLE_OEM_HOOK_REQUEST` |
| 请求 | 119 | `MZ_CRBT_ENABLE_OEM_HOOK_REQUEST` |

## 比对范围

[核心常量差异](core-diff.txt) 依次记录类、字段、小米值、Flyme 值，None 代表对应类没有这个静态整数字段。第一行是小米、Flyme 和共有项数量。范围见 [比对脚本](cmp.py)。共有的 1228 个同名静态整数在此次提取中未检出数值冲突。额外条目还包括数据业务配置、部分 MTK 失败原因及系统策略常量，不能据此认定本机上报错误。

本次分析基于两套 ROM 的本地代码及 Flyme 下的双卡抽样。没有逐种运行原厂和移植系统的通话、IMS、LTE、漫游、切卡和卫星场景。不能视为所有基带私有协议的穷举，也不能推广到其他移植包。

