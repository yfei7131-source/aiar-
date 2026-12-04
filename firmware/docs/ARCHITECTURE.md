# ZYD HALO A0 固件核心架构说明（FW-02 / `INT-02-CR01-R5-R6-R3`）

- **状态声明**：**`NOT FROZEN / NOT FOR FAB`**
- **适用阶段**：R3 固件与硬件适配（继承 FW-01 核心，新增 R2 真实 PCB 问题隔离防护、I2C 双总线/复用路由、四电池可观测性诚实建模、音频流控帧与安全双槽 DFU）

---

## 1. 分层设计（可迁移、未冻结硬件解耦）

1. **应用编排层 (`fw_app.c`)**：串联协作调度器、优先级事件队列、四电池管理、温控功耗治理、系统状态机与统一协议引擎；支持 I2C 总线故障与音频反压状态注入。
2. **协议引擎层 (`protocol_engine.c`, `sha256_hmac.c`)**：
   - 严格实现 `interfaces/device_protocol/DEVICE_PROTOCOL.json` **`v1.1.0`**，并 **100% 向后兼容 `v1.0.0`**（`SW-01` 客户端与 `TV-01..TV-12` 无需任何修改即可认证通信）。
   - `hello` 根据客户端请求版本与特性列表协商 `"1.0.0"` 或 `"1.1.0"`；`auth.verify` 按请求信封版本校验 HMAC-SHA256，支持 Nonce 单次消费防重放、Session Epoch 防陈旧请求、Request ID 去重。
   - **音频帧与流控（`v1.1.0`）**：`voice.request.start` 返回信用窗口流控参数（`credit_window`、`credits_granted=16`、`backpressure`）；`voice.audio.chunk` 校验序列号连续性（`1509`）、解码长度一致性（`1511`）、高水位反压暂停（`1510`），同时向后兼容 `v1.0.0` 首帧 `chunk_seq=1` 行为。
   - **通道物理约束**：BLE 控制通道严格拒绝原始 16 kHz PCM（256 kbps）、摄像头 JPEG 帧及大体积 OTA 分片（`1501`）。
3. **安全双槽 DFU 管理器 (`dfu_mgr.c`)**：
   - 状态机覆盖 `IDLE -> PREPARED -> RECEIVING -> VERIFYING -> READY_TO_REBOOT -> PENDING_CONFIRM / ROLLBACK_ARMED` 及异常恢复态 `FAILED_RECOVERED`。
   - 对每一片 `ota.chunk`（或 Wi-Fi HTTP 分片）执行严格顺序与偏移校验（`1605`），并在接收过程中使用 `halo_sha256_update` 执行真实字节流增量 SHA-256 运算。
   - 任意校验失败（`1603`）立即中止写入、保持当前活动槽位不变、维持 `rollback_armed = true` 并进入 `FAILED_RECOVERED`。
   - 始终输出 `usbc_physical_transport_verified = false`，绝不宣称 USB-C 物理传输已完成实机验证。
4. **系统控制核心 (`state_machine.c`, `battery_mgr.c`, `power_mgr.c`, `event_queue.c`, `scheduler.c`)**：
   - **四电池可观测性管理 (`battery_mgr.c`)**：独立建模 `right_base`、`right_detachable`、`left_base`、`left_detachable`；显式维护 `measurement_state`（`measured` / `estimated` / `unavailable`）、`valid_mask`、`hw_prot_observable`、`charger_state`、`unknown_channel_mask` 与 `telemetry_capability`（`full_measured` / `degraded_partial` / `unmeasured_estimated`）；当存在双 `BQ27427` `0x55` 冲突或槽位不可测时，明确上报故障码 `2011` / `2012` 并阻断无 USB-C 供电的 OTA，**严禁伪造实测电量**。
   - **热插拔与低电迟滞**：可拆电芯优先（`DETACHABLE_PRIMARY`），双拆时平滑切至基础电芯降载（`BASE_ONLY_DERATED` + 故障码 `2016`）；3.20 V 软件截止、3.45 V 迟滞恢复；JEITA >45 °C、湿态切断或硬件保护触发时立即关闭充电。
   - **6 温区与 A1 功率门控**：监控 4 电芯 + 2 皮肤 NTC（含 `sensor_validity_mask`，缺失触发 `2014`）；39.0 °C 降载、40.5 °C 关键限流、42.0 °C 停机；无 `OPT_DET` / `PACK-EXT` 时硬锁 A1 `M4`/`M5`。
5. **I2C 逻辑器件路由层 (`hal_i2c_router.h`, `src/drivers/i2c/i2c_router.c`)**：
   - 将 `BQ27427_RIGHT`、`BQ27427_LEFT`、`TCA6408A`、`BMI270`、`TUSB320L` 与底层物理总线解耦。
   - 原生支持 **方案 A（推荐：ESP32-S3 双硬 I2C `I2C0` PCB1 + `I2C1` PCB2）** 与 **方案 B（单总线 + `TCA9543A` 0x70 双路复用器）**。
   - 初始化与寻址期主动检测单总线双 `0x55` 冲突并返回 `HALO_ERR_I2C_ADDR_CONFLICT`；当 `bmi270_vddio_matched == false` 时硬阻断 `BMI270` 访问并返回 `HALO_ERR_LEVEL_MISMATCH`（防范 R2 审计发现的 `1.8V VDDIO / 3.3V I2C` 过压风险）；当 `usbc_tusb320l_i2c_routed == false` 时阻断 `TUSB320L` 访问（对应 R2 `J_TAIL_3` 缺 I2C 线）。
6. **可配置板级支持层与 ESP32-S3 保护骨架 (`bsp_profiles.c`, `esp32s3_hal_adapter.c`)**：
   - 预置 `HOST_MOCK`、`ESP32-S3FH4R2 + PACK-142`、`ESP32-S3-PICO-1-N8R2 + PACK-149`、`ESP32-S3-PICO-1-N8R8 + PACK-149` 四个未冻结候选配置；全部物理引脚默认为 `HALO_PIN_UNASSIGNED (-1)`。
   - `halo_bsp_is_ready_for_real_hw_flash()` 强制要求 `pins_frozen && hardware_validated && i2c_topology != UNCONFIRMED && bmi270_vddio_matched && 无单总线 0x55 冲突`；未满足前 `halo_esp32s3_hal_bind_guarded()` 与 `halo_esp32s3_bmi270_init_guarded()` 严格拒绝绑定硬件。

---

## 2. 硬件冻结后迁移步骤（不重写固件核心）

当 `00_MAIN` 发布正式冻结的 `contracts/HARDWARE_INTERFACE.json`（关闭 `WAIT_contracts_HARDWARE_INTERFACE` 及 R2 网表 ECO 项）后：
1. 在 `bsp_profiles.c` 新增冻结 EVT 板级配置（填入实板 GPIO、ADC1 通道、确认后的 I2C 拓扑与地址，确认 `BMI270` 电平与 `TUSB320L` 走线 ECO 后置 `pins_frozen = true`）。
2. 在 `esp32s3_hal_adapter.c` 绑定标准 ESP-IDF v5.x 外设驱动（NimBLE GATT、`esp_wifi` SoftAP、`driver/i2c_master`、`driver/i2s_std`、`esp_adc`、`esp_ota_ops`、USB-CDC）。
3. 使用已安装的 `idf.py` / `xtensa-esp32s3-elf-gcc` 完成目标 MCU 交叉编译，并在 EVT 实板复跑全部 18 组共享协议测试向量（`TV-01..TV-18`）与实机 USB-C 物理传输验证，解除 `BLOCKED` 门禁。
