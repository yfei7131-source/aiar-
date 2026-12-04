# ZYD HALO A0 固件核心架构说明

## 1. 分层设计（可迁移、未冻结硬件解耦）

1. **应用编排层 (`fw_app.c`)**：串联协作调度器、优先级事件队列、四电池管理、温控功耗治理、系统状态机与统一协议引擎。
2. **协议引擎层 (`protocol_engine.c`, `sha256_hmac.c`)**：严格实现 `interfaces/device_protocol/DEVICE_PROTOCOL.json` v1.0.0（零堆分配、纯 C11 SHA-256/HMAC-SHA256 挑战响应、Nonce 防重放、Session Epoch 防陈旧请求、Request ID 去重、BLE/Wi-Fi 通道带宽隔离、隐私与物理配对门禁）。
3. **系统控制核心 (`state_machine.c`, `battery_mgr.c`, `power_mgr.c`, `event_queue.c`, `scheduler.c`)**：
   - **状态机**：`BOOT` → `STANDBY` ↔ `ACTIVE` / `OTA_MAINTENANCE`，任意状态遇安全故障立即切入 `FAULT`（锁存直至故障位清零后经 `RECOVERY` 回归 `STANDBY`），低电切入 `LOW_BATTERY`（3.20 V 截止，3.45 V 迟滞恢复）。
   - **四电池管理**：独立跟踪 `right_base`、`right_detachable`、`left_base`、`left_detachable` 四槽位，`DETACHABLE_PRIMARY` → `BASE_ONLY_DERATED` 热插拔连续供电；动态控充（湿态/硬件保护/JEITA >45 °C 立即停充）；`hw_protection_primary = true` 不可更改。
   - **6 温区与 A1 预留功耗治理**：监控 4 电芯 + 2 皮肤 NTC（39.0 °C 降载警告、40.5 °C 关键限流、42.0 °C 保护停机）；`OPT_DET` 与 `EXT_ID` 联合门控，无 `PACK-EXT` 时硬锁 A1 `M4`/`M5` 高功耗档位。
4. **可配置板级支持层 (`bsp_board_config.h`, `bsp_profiles.c`)**：支持 `HOST_MOCK`、`ESP32-S3FH4R2 + PACK-142`、`ESP32-S3-PICO-1-N8R8 + PACK-149` 候选配置切换；未冻结引脚全部为 `HALO_PIN_UNASSIGNED (-1)`，未冻结 I2C 地址为 `0x00`。
5. **HAL 与驱动层 (`hal_interfaces.h`, `drivers/mock/`, `drivers/esp32s3_stub/`)**：
   - 所有外设（时间、GPIO、I2C、ADC、四电池硬件感知、音频、摄像头+隐私互锁、BLE/Wi-Fi、USB-C 维护/双区 OTA）均以函数指针 vtable 注入。
   - `esp32s3_hal_adapter.c` 在 `halo_bsp_is_ready_for_real_hw_flash(cfg) == false` 时强制返回 `HALO_ERR_HW_UNFROZEN`，杜绝编造寄存器或引脚。

## 2. 硬件冻结后迁移步骤（不重写固件核心）

当 Agent 0 完成 INT-02 电源收口并冻结 `HW-DEP-01` 至 `HW-DEP-10` 后：
1. 在 `bsp_profiles.c` 新增冻结板级配置（填入实板 GPIO、ADC1 通道、双 `BQ27427` 总线方案与 I2C 地址，并置 `pins_frozen = true`）。
2. 在 `drivers/esp32s3_stub/esp32s3_hal_adapter.c` 绑定标准 ESP-IDF v5.x API（NimBLE GATT、esp_wifi SoftAP、driver/i2s_std、esp_ota_ops、USB-Serial-JTAG）。
3. 复用全部上层 `src/core/` 代码与 `interfaces/device_protocol/test_vectors/protocol_vectors.json` 在实板执行硬件在环（HIL）验证。
