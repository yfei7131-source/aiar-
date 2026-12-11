# IC01-R1-Q (QF2)｜GAP-R1P-OTA-01 全量 OTA Flash 写入口只读边界研究

> **范围约束**：本文件与对应反例测试 strictly **只读审查** 固定生产基线 `0ca5e6a9`（`dfu_mgr.c` Blob `44b09c12...`、`battery_mgr.c` Blob `0d825808...`、`protocol_engine.c` Blob `afd59e26...`），**未修改任何生产或隔离 OTA 代码，不实施生产 OTA 架构**。

---

## 1. 固定生产 `0ca5e6a9` 全部 OTA Flash 写入口调用链

| # | 协议/应用入口 | 核心函数 | 底层 Flash/HAL 写调用 | 现行安全检查 | 实际物理 Flash 动作（ESP-IDF 映射） |
|---|---|---|---|---|---|
| 1 | `dfu.prepare` (`protocol_engine.c:1204`) | `halo_dfu_prepare()` (`dfu_mgr.c:23-95`) | `hal->usbc.ota_begin()` (`dfu_mgr.c:68`) | `halo_bat_is_safe_for_ota(bm)` + 热状态（临界/关机） | 擦除/准备目标 OTA 分区（`ota_1`/`ota_0`，高达 1.5 MB 扇区擦除，持续数十至数百 ms，45–65 mA 浪涌） |
| 2 | `dfu.chunk` (`protocol_engine.c:1246`) | `halo_dfu_write_chunk()` (`dfu_mgr.c:97-135`) | `hal->usbc.ota_write_chunk()` (`dfu_mgr.c:123`) | **无任何供电/电池/湿水/热/硬件保护检查！**（函数签名甚至未传入 `bm`、`pm`） | 每次写入高达 16 KB Flash 编程（高频反复 45–65 mA 浪涌） |
| 3 | `dfu.commit` (`protocol_engine.c:1265`) | `halo_dfu_commit()` (`dfu_mgr.c:137-179`) | `hal->usbc.ota_commit()` (`dfu_mgr.c:166`) | **无任何供电/电池/湿水/热/硬件保护检查！** | 擦写 `otadata` 分区切换下次启动槽位（掉电可致启动元数据损坏） |
| 4 | `dfu.confirm_boot` (`protocol_engine.c:1280`) | `halo_dfu_confirm_boot()` (`dfu_mgr.c:181-196`) | `(void)hal->usbc.ota_confirm_boot()` (`dfu_mgr.c:187`) | **无供电/安全检查，且丢弃 HAL 返回值！** | 写 `otadata` 确认新镜像有效并解除回滚保护 |

---

## 2. 实际准入绕过风险与只读反例实证（`logs/qf2_ota_0ca5e6a9_counterexamples.log`）

以下 5 项绕过均已在**未修改的固定生产 `0ca5e6a9`** 上原生编译运行复现（`5/5 REPRODUCED`，`exit_code=0`）：

1. **`CE-OTA-01`（单电芯应急态绕过 `prepare`）**：仅 1 颗 `RB` 电芯（`3600 mV`、`SOC=40% >= 30%`、`shed_state=EMERGENCY_SHUTDOWN`）-> `halo_bat_is_safe_for_ota()` 仅看 `!low_battery_latched && soc >= 30%` 返回 `true`，`halo_dfu_prepare()` 返回 `HALO_OK` 并启动 OTA 分区准备！
2. **`CE-OTA-02`（0 电芯 + 不安全 0 mA USB 绕过 `prepare`）**：`cells=0`、`vsys=0 mV`、`usbc.attached=true` 但 `max_current_ma=0 mA` -> `battery_mgr.c:1171` 仅凭 `if (bm->usbc_power_present) return true;` 直接放行 `halo_dfu_prepare()`！
3. **`CE-OTA-03`（`HW_SHED_N` 硬件快速降载有效时绕过 `prepare`）**：`GPIO35 HW_SHED_N` 已拉低且 `shed_state=HW_SHED_ACTIVE` -> `halo_bat_is_safe_for_ota()` 未检查 `hw_shed_n_asserted` / `shed_state` / `safe_state_latched`，`halo_dfu_prepare()` 仍返回 `HALO_OK`！
4. **`CE-OTA-04`（传输中途跌落至湿水 + 1 电芯 `3120 mV` 仍继续写 Flash 块）**：`prepare` 通过后发生湿水故障并跌至单电芯 `3120 mV`，调用 `halo_dfu_write_chunk()` 仍返回 `HALO_OK` 并向 Flash 写入 16 B 块（`hw.ota_written_bytes=16`）！
5. **`CE-OTA-05`（湿水单电芯仍执行 `commit` 写 `otadata`，且 `confirm_boot` 吞掉 `HALO_ERR_IO`）**：在湿水 + 1 电芯 `3050 mV` 下 `halo_dfu_commit()` 返回 `HALO_OK`；注入 `ota_confirm_boot() -> HALO_ERR_IO` 时，`halo_dfu_confirm_boot()` 丢弃错误码，仍返回 `HALO_OK` 并将状态改为 `HALO_DFU_IDLE`！

---

## 3. 最小隔离验证与未来整改边界建议（仅提案，未实施/未冻结）

1. **统一 Flash 写前置门禁复用（禁止双标准）**：未来获批生产整改轮中，建议将 `halo_dfu_prepare`、`halo_dfu_write_chunk`、`halo_dfu_commit`、`halo_dfu_confirm_boot` 统一接入与 QF1 同源的供电/安全准入逻辑（且 OTA 连续大块擦写对供电要求**严于**单次 NVS 写，建议至少要求：`>=3` 节健康电芯或经过验证的稳定多支路 + 合格外部供电、`VSYS >= 候选安全门限`、连续来源绑定稳定驻留、无湿水/硬件保护/`HW_SHED_N`/热临界/未知遥测、非 `EMERGENCY_SHUTDOWN`/`RECOVERY_HOLD`）。
2. **传输中逐块复检与强制中止**：扩展 `halo_dfu_write_chunk()` / `halo_dfu_commit()` 传入 `const halo_fw_app_t *`（或 `bm`/`pm` + 统一门禁回调）；若传输中途发生任一电芯跌落、来源切换、湿水、`HW_SHED_N` 或欠压，立即调用 `halo_dfu_abort(dfu, hal, 1604)` 并保持 `rollback_armed = true`、停止后续 Flash 写。
3. **启动确认错误处理**：`halo_dfu_confirm_boot()` 不得丢弃 `hal->usbc.ota_confirm_boot()` 返回值；在供电未达标或返回 `HALO_ERR_IO` 时保持 `HALO_DFU_PENDING_CONFIRM` / `rollback_armed = true` 并延迟重试，防止未确认镜像假标为 `IDLE`。
4. **原始与新候选证据严格分列**：本轮 `0ca5e6a9` 原始 OTA 路径的 5 项绕过证据位于 `logs/qf2_ota_0ca5e6a9_counterexamples.log`；任何未来隔离 OTA 补丁须另行独立验证并补充实体 ESP-IDF 分区掉电回滚测试（当前 `BLOCKED / NOT_RUN`）。
