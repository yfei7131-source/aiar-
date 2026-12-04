# ZYD HALO SW-02｜IC01 功能差距矩阵、跨窗口交接清单与门禁建议

- **执行窗口**：`03_SW`（分支 `agent/sw-02`，PR #10 OPEN；中央管理基线 `81b03afa7c0262f8b7ad2db6edc483978b0614c8`）
- **当前出口状态**：**`CONDITIONAL`**（IC01-1 主机/模拟器/APP v1.1.0 增量联调全部 `PASS`；真实云端 AI、Android 实体手机/模拟器、iOS 原生 Xcode 构建、实体 A0 硬件为 `BLOCKED`；IC01-3 正式 SNAP-1/FINAL 硬件接口回归为 `WAIT_INPUT`）
- **治理红线**：`NOT FROZEN / NOT FOR FAB`，38 项系统门禁维持原管理状态（6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED），不自动合并 `main`，不放行 `INT-03`，不触碰独立光学仓库。

---

## 1. SW-02 IC01 核心交付与能力差距矩阵

| 领域 / 需求 | R3 首批基线 (`25aa20bb`) | IC01 当前状态 (`agent/sw-02`) | 验证结论 | 与 A0/A1 正式产品差距 |
|---|---|---|---|---|
| **协议真实适配 (`zyd.halo.device_protocol`)** | 绑定 `agent/fw-01` v1.0.0 (`12/12` 向量)，等待 FW-02 候选 | **已正式切换至 `agent/fw-02` `v1.1.0`** (`92207723...`, SHA-256 `d4f598a3...`)：`18/18` 共享向量全部通过（`TV-01..12` 旧版 + `TV-13..18` v1.1.0）、47 错误码 + 16 故障码完整映射、对 `agent/fw-01` v1.0.0 模拟器自动降级联调通过；**零私有字段** | **PASS**（`18/18` v1.1.0 向量 + `1/1` v1.0.0 降级 E2E） | 物理 BLE 5.0 2M MTU 分片与真机射频抖动待 A0 实体板验证 |
| **音频帧规范、流控与异常恢复** | 基础单并发背压 (`1202`/`1204`)、心跳、退避重连与 `1104` 恢复 | 新增 v1.1.0 0-based 音频帧元数据（`frame_seq`, `frame_timestamp_ms`, `format`, `byte_length`, `frame_error`）与信用窗口流控字段；实测覆盖 **`1510` 反压暂停、`1511` 长度不匹配、`1509` 序号断层**、以及 `1202`/`1204`/`1104`/取消恢复 | **PASS**（02_FW v1.1.0 模拟器实测） | 手机端原生实时麦克风录音插件与真机 BLE/Wi-Fi 切换低时延待实机验证 |
| **四电池与 6 区温控 v1.1.0 可观测性** | 解析 4 槽位与缺省/未装入不可测 | 完整消费 v1.1.0 `telemetry_capability`、`unknown_channel_mask`、`soc_source`、单芯 `measurement_state` / `valid_mask` / `hw_prot_observable` / `charger_state` / `fault_codes` 与 `active_fault_codes` (`2001`–`2016`)；屏蔽不可测/冲突槽位伪读数并透出 `2011`（I2C 0x55）、`2012`（不可测）、`2013`（BMI270）及 APP UI 展示 | **PASS**（单元 + v1.1.0 模拟器 E2E + Flutter Widget 测试） | 4 电芯与 2×`BQ27427`/ADC/NTC 物理通道映射待 `00_MASTER` 发布正式 **SNAP-1** `contracts/HARDWARE_INTERFACE.json`（`WAIT_SNAP1_HARDWARE_INTERFACE`） |
| **DFU v1.1.0 能力协商与失败回滚** | 仅保留 `1601`–`1604` 错误码常量，未联调 DFU 闭环 | 完整实现 `dfu.capabilities.get`、`dfu.status.get`、`ota.prepare`、`ota.chunk`（仅 `wifi_media` / `usbc_maintenance`，严禁 `ble_control`）、`ota.commit`、`ota.rollback_confirm` 及 FastAPI/APP 接口；实测覆盖 `1604` 安全锁闭、`1605` 乱序、`1603` 摘要不匹配 → `FAILED_RECOVERED` + `rollback_armed=true` 及多片提交闭环；**显式保留 `usbc_physical_transport_verified=false`** | **PASS（模拟器闭环）** / **BLOCKED（物理 USB-C/EVT 硬件）** | 生产级 ECDSA-P256 固件签名与实体 PCB3/TUSB320L USB-C DFU 待 EVT 硬件就绪 |
| **音频采集 → 授权 AI → 语音反馈与安全脱敏** | WAV 上传、内存临时回放、脱敏、无 Key `BLOCKED` | 完整继承并在 v1.1.0 真实三进程烟测（模拟器 + Runtime + Flutter Web UI）复验通过；新增接口与日志全链路经 `sanitize_obj` 脱敏，零密钥入库 | **PASS（Mock/本地 WAV）** / **BLOCKED（真实云端 AI 无授权 Key）** | 待本地环境配置 `GEMINI_API_KEY` 或 `OPENAI_API_KEY` 执行真实模型外呼测试 |
| **Android 构建与实机测试** | `0.2.0+2` arm64 debug APK 构建与 v2 签名 | `android/` 原生 Kotlin/Gradle 零改动；因 Dart v1.1.0 UI/模型增量更新，重编 `0.2.1+3` arm64 debug APK（`77,451,845B`, SHA-256 `e45f0221...`）并核验 v2 签名通过；`adb devices` 为空 | **PASS（仅构建）** / **BLOCKED（无实体手机/模拟器）** | 需真实 Android 手机（USB `adb`）安装实跑与实体 BLE 联调 |
| **iOS 增量静态检查** | 通道对称与 `Info.plist` 静态检查 | `ios/` 原生文件零改动，静态对称性检查维持 `PASS`；Windows 主机无 macOS/Xcode 签名构建环境 | **PASS（仅静态）** / **BLOCKED（无 macOS/Xcode）** | 需 macOS + Xcode + Apple 签名证书 + 真机 iPhone 实测 |

---

## 2. 跨窗口交接状态（已解决 vs 明确 `WAIT_INPUT` / `BLOCKED`）

### 已闭环消费的上游输入
- **`WAIT_FW02_PROTOCOL_CANDIDATE` → `RESOLVED_CONSUMED`**：已消费 `02_FW` 分支 `agent/fw-02` @ `9220772352e0f7f7c3b9caadd58e714fa74ac4a1` 的 `interfaces/device_protocol/` 全部 4 份产物（`DEVICE_PROTOCOL.json` SHA-256 `d4f598a367a5061315ee472fc82a32e59412d0d9030061ca34967a9407655f0a`、`protocol_vectors.json` SHA-256 `e8fab1640737953cfa7ae54bfe4ce19032655589458c63f2d51a23d7c14716bb`、`mock_glasses_device.py` SHA-256 `bd8e8306bdb162e20321d0c40b120fbbff08968e555c3fc455f55fb41f03e486`、`mock_client.py` SHA-256 `d8da18d5845c7a1d2795f028677876585a8bb5e47f281776ae4e02134c898369`）。
- **向 `02_FW` 的联调细微对齐反馈（非阻塞）**：在联调 `mock_glasses_device.py`（`92207723`）时观察到两处 Schema 与模拟器小幅差异，SW-02 已做兼容读取，建议 `02_FW` 在下一迭代顺手对齐：
  1. `mock_glasses_device.py` L462–463 在 `skin_ntc_valid_mask & 0x03 != 0x03` 时写入故障码 `2014`，而 `DEVICE_PROTOCOL.json` 将 `2014` 定义为 `F_PRIVACY_INTERLOCK_UNVERIFIED`（NTC/传感通道不可用对应 `2012`）。
  2. `dfu.capabilities.get` / `dfu.status.get` 在模拟器中键名为 `transports` / `max_slot_bytes` / `expected_size_bytes` / `expected_next_seq`，而 Schema 文档键名为 `supported_transports` / `max_image_bytes` / `expected_bytes` / `next_expected_seq`。

### 当前受阻与等待输入（已按停机规则停止受阻子任务，不轮询）
1. **`WAIT_INPUT` — `WAIT_SNAP1_BASELINE_LOCK`（IC01-3，Owner: `00_MASTER`）**：
   - 所需输入：正式发布的 **SNAP-1** `contracts/BASELINE_LOCK.json`（含三板/网表/规则/坐标 SHA-256 与 `SNAP_1.status == "PUBLISHED"`）。
   - 当前观察：`agent/master-r5-r6-r3` @ `79af0b682544151acf443e313ee51a359d41c285` 中 `SNAP_1.status == "NOT_GENERATED"`（状态 `ECO_STAGED_NOT_SNAP1`）。
2. **`WAIT_INPUT` — `WAIT_SNAP1_HARDWARE_INTERFACE`（IC01-3，Owner: `00_MASTER` / `02_FW`）**：
   - 所需输入：经 `02_FW` 签认且绑定 SNAP-1 的 `contracts/HARDWARE_INTERFACE.json`（明确四电池采样/双 BQ27427 I2C0+I2C1/BMI270 3V3 VDDIO/TUSB320L 模式与隐私 LED 反馈）。
   - 当前观察：`agent/master-r5-r6-r3` @ `79af0b68...` 为 `1.0.0-draft-r6r3`，关键决策仍标注 `STAGED_IN_ECO_CANDIDATE_AWAITING_FW02_CONFIRMATION`。
3. **`WAIT_INPUT` — `WAIT_FINAL_REGRESSION`（IC01-3，Owner: `00_MASTER` / `01_QA` / `02_FW`）**：
   - 所需输入：SNAP-1 → EDA-03 → QA-02 独立准入后的 FINAL 锁定基线及受影响协议/接口变化清单。
4. **`BLOCKED` — `WAIT_AUTHORIZED_API_KEY`（IC01-1，Owner: 本地运行环境）**：
   - 本地 `GEMINI_API_KEY` / `OPENAI_API_KEY` 均未设置；真实云端模型调用保持 `BLOCKED`（零外呼、零伪造）。
5. **`BLOCKED` — `WAIT_PHYSICAL_ANDROID_AND_IOS_MACOS`（IC01-1，Owner: 实机测试环境）**：
   - `adb devices` 为空且无 Android 模拟器；Windows 主机无 macOS/Xcode 签名构建环境；A0 硬件 `NOT_FROZEN` 且无实体眼镜板。
