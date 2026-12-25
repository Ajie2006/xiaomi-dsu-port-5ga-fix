# 小米系底包 DSU 移植系统 5G-A 显示不正常问题修复方案

针对**小米系原厂底包（HyperOS / MIUI 基带与 RIL）+ DSU / 第三方移植系统（如 Flyme Android 16）**在同卡同地原厂可正常显示 5G-A、移植后却无法触发或显示异常的问题，提供两套逻辑等价的修复方案：

1. **原生 ROM 固化方案（`native/`，免 Hook / 免 LSPosed）**：直接修改解包后的 `system` 分区框架 JAR，重打包刷入 `system.img` 即可生效。
2. **LSPosed 模块方案（`lsposed/`，2.3 双卡版）**：仅作用域 `com.android.phone`，适合快速验证、对比日志或不想改框架的场景。

> 本方案**不刷写基带、不修改 NV/EFS、不伪造辅载波带宽/频点**，严格以同卡实际 PS 注册与高通图标回调为依据。

---

## 问题根因

在小米系底包上运行非小米电话框架（如 Flyme）时，存在四处核心协议与判定差异（详细分析见 [docs/Radio-Differences.md](docs/Radio-Differences.md)）：

| 环节 | 小米底包 / RIL 行为 | 移植系统（Flyme）默认行为 | 本方案处理 |
| --- | --- | --- | --- |
| **注册类型（RAT）** | 小米 RIL 上报 `30` 表示 `NR_CA` | `ServiceState.rilRadioTechnologyToNetworkType()` 无 `30` 分支，映射为 `UNKNOWN (0)` | 兼容 `30 -> 20 (NR)`；PS 域 WWAN 已注册时保留 `isUsingCarrierAggregation=true` |
| **高级网络图标判定** | 依据本卡注册状态 + 高通 `mNrIconType == 2`（基础图标为 `1`） | 依赖魅族私有 OEM Hook 辅小区计数（`mNr5GNumScell`），小米基带不上报该计数 | 按每张卡独立判定：`PS 已注册 && nrState == 3 && (NR 或 LTE) && qti == 2` |
| **状态栏与 Android 显示回落** | 高通图标从 `2` 回落 `1` 时同步更新显示 | 仅图标回调变化时，Android `TelephonyDisplayInfo` 可能滞留在 `NR_ADVANCED (5)` | 同步更新 Flyme `setNrCaState` 与 Android `NR_ADVANCED (5)`，并在图标回落时主动刷新 |
| **物理信道信息** | 聚合时 HAL 可能上报 `rat=0`、带宽为 `0` | 应用层读取到 `UNKNOWN` 或缺失主载波频段/频点/PCI | 仅在发布副本中以同卡 `CellIdentityNr` 校验并补全主载波频段/ARFCN/PCI；确认 NR-CA 且上下文一致时推断载波类型，不修改原始 HAL 包 |

---

## 目录结构

```text
.
├── native/                     # 方案一：原生 ROM 固化补丁（免 Hook）
│   ├── ManetNrNative.java      # 双卡 5G-A 核心判定、开关联动、显示同步与物理信道补全
│   ├── patch_fw.py             # framework.jar 原位 DEX 补丁（30 -> 20）
│   ├── patch_tel.py            # telephony-common.jar 原位 DEX 补丁（CA 标志）
│   ├── patch_mz.py             # meizu-telephony-common.jar 注入与接入脚本
│   ├── patch_qti.py            # qti-telephony-common.jar 补丁（开发者选项载波聚合开关联动小米基带）
│   ├── apply_dna.py            # 部署到 DNA 解包目录并清理旧缓存/同步配置表
│   └── Restore-DNA.cmd         # DNA 一键回退脚本
├── lsposed/                    # 方案二：LSPosed 2.3 模块源码与测试
│   ├── Bridge.java             # Xposed 挂钩实现
│   ├── Rules.java              # 纯规则判定（无全局缓存）
│   ├── StockRead.java          # 原厂 MiRilHook 只读诊断查询（可选）
│   ├── TestRules.java          # 179 项规则单元测试
│   ├── AndroidManifest.xml
│   ├── build.py                # 模块构建脚本（需自行提供本地依赖与签名）
│   ├── check.py                # ADB 只读双卡状态诊断脚本
│   └── README.md               # 2.3 模块详细说明
└── docs/
    └── Radio-Differences.md    # 小米底包与 Flyme 电话框架差异分析
```

---

## 方案一：原生 ROM 固化（推荐，免 LSPosed）

涉及 `system` 分区 3 个框架 JAR，以及（如需修复开发者选项「5G 载波聚合」开关）`system_ext` 分区 1 个 JAR：

1. **`system/framework/framework.jar`（`classes3.dex` 原位补丁）**：保持原 `code_item` 长度、`map_list` 与 Android 16 `hiddenapi_class_data_item` 完全不变，在 `ServiceState.rilRadioTechnologyToNetworkType(int)` 中增加 `30 -> 20`。
2. **`system/framework/telephony-common.jar`（`classes.dex` 原位补丁）**：保持原 `code_item` 长度与 `hiddenapi` 不变，在 `CellularNetworkService$CellularNetworkServiceProvider.getNetworkRegistrationInfoAidl` 中，当 `RegStateResult.rat == 30`、PS 域、WWAN 且已注册时设置 `setIsUsingCarrierAggregation(true)`。
3. **`system/framework/meizu-telephony-common.jar`**：注入 `ManetNrNative`，接入 `MzServiceStateTracker`（`updateNrCaState`、`updateNrStateAndNotify`）与 `MzGsmCdmaPhone`（`notifyServiceStateChanged`、`mzSetNrCaEnable` 及覆写 `notifyDisplayInfoChanged`、`notifyPhysicalChannelConfig`），读取 `Settings.Global.mz_nr_ca_enable` 并在切换开关时即时刷新状态栏与 Android 显示。
4. **`system_ext/framework/qti-telephony-common.jar`（`patch_qti.py`，可选但推荐）**：将 `QtiRilInterface.qcRilSetNrCaEnable(boolean, int)` 从魅族私有 OEM Hook `0x81f4e` 改为小米 `QCRILHOOK_FEATURE_CTL_CMN (0x802b0)`，按卡槽向小米基带发送 feature `7`（NR-CA）与 feature `20`（5G-A）开关指令，使开发者选项中的「5G 载波聚合」开关实际生效。

### 使用步骤（参考）

1. 根据你的本地环境调整 `native/*.py` 中的解包目录、JDK、`d8.jar`、`baksmali.jar` / `smali` 路径与目标偏移（不同 ROM 版本的 `code_off` 与 `method_id` 需重新核对）。
2. 先备份原始 JAR、`.fsv_meta`、预编译缓存及 `system_fs_config` / `system_file_contexts`。
3. 依次运行 `patch_fw.py`、`patch_tel.py`、`patch_mz.py`、`patch_qti.py`，并通过 `zipalign -c 4` 及真机 `dex2oat64 --compiler-filter=verify` 校验。
4. 运行 `apply_dna.py` 写入解包目录，删除这 3 个 `system` JAR 对应的 `.fsv_meta` 与旧预编译缓存（`boot-framework.*`、`boot-telephony-common.*`、`oat/arm64/meizu-telephony-common.*`），同步更新 `system_fs_config` 与 `system_file_contexts`，并将新的 `qti-telephony-common.jar` 写入 `system_ext/framework/`（同时清理其旧 `.odex`/`.vdex`/`.fsv_meta`）。
5. 重新打包并刷入 `system.img` 和 `system_ext.img`。

> **注意**：
> - 若此前装过 LSPosed 方案，刷入原生版后请在 LSPosed 中禁用或卸载模块，避免重复生效。
> - 因 `framework.jar` / `telephony-common.jar` 位于 `BOOTCLASSPATH`，首次开机时 ART `odrefresh` 会自动重建 boot image 缓存，开机略慢属正常现象。

---

## 方案二：LSPosed 模块（2.3）

适合不改 ROM 框架或需要实时对比 `PS raw / ca / qti / Flyme5GA / Android override` 日志的场景：

- **规则单元测试**：
  ```bash
  javac -d build/test lsposed/Rules.java lsposed/TestRules.java
  java -cp build/test dev.manet.unicomnr.TestRules
  ```
- **构建说明**：本仓库不包含任何签名密钥或小米/魅族闭源库文件。构建 APK 需自行配置本地 JDK、Android Build-Tools（`d8`、`aapt2`、`zipalign`、`apksigner`）、`framework-res.apk` 以及从原厂镜像提取的库文件（参见 [lsposed/README.md](lsposed/README.md)）。
- **只读诊断**：连接 ADB 后运行 `python lsposed/check.py` 可查看双卡当前快照与最近一次状态变化（不切卡、不发流量）。

---

## 已知限制与免责声明

- 本仓库仅包含适配逻辑源码、补丁脚本与差异分析文档，**不包含任何闭源厂商 ROM、框架 JAR 或签名密钥**。
- 原生原位补丁脚本中的 DEX 偏移、字段/方法索引对应特定版本 Flyme Android 16，跨版本迁移前必须先检查偏移并通过 `dex2oat64 --compiler-filter=verify` 验证。
- 辅载波真实带宽/频点、魅族开关向小米基带的写入、以及未验证的 LTE 增强 / VoNR / 锁频 / 卫星等私有指令均未做伪造或强制替换。
- 修改系统框架存在变砖或无法开机风险，请在操作前务必做好分区备份。
