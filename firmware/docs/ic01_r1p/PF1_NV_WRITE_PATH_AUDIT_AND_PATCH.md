# IC01-R1-P (PF1 & PF2)｜GAP-R1O-02 全量 Flash/NVS 写路径审计与最小隔离补丁报告

> **治理声明**：`NOT FROZEN / NOT FOR FAB / ISOLATED CANDIDATE ONLY`  
> 唯一授权写入目录：`firmware/docs/ic01_r1p/`。固定生产基线 `0ca5e6a9`（含 `firmware/src/`、`firmware/include/`、正式配置、镜像、`FW02_SHA256_MANIFEST.json`）**零改动**。主机测试仅验证逻辑，不冒充物理 Flash 掉电或 EVT 实测（`NOT_RUN`）。

---

## 1. 固定生产树（`0ca5e6a9`）全量 Flash / NVS 写入口审计

经全仓库静态扫描（`firmware/src/`、`firmware/include/`、`firmware/tests/`），生产固件中存在 **两套** 非易失 Flash/NVS 写子系统：

### 1.1 主目标子系统：双槽 A/B 应急状态持久化（`fw_app.c` -> `hal->persist.write_nv_slot`）

底层目标绑定位于 `esp32s3_hal_adapter.c:331-341`（`nvs_open("halo_emerg") -> nvs_set_blob("slot_a"/"slot_b") -> nvs_commit()`，在无 ESP-IDF SDK 时 `halo_esp32s3_bind_persist_hal()` 诚实返回 `HALO_ERR_UNSUPPORTED`）。所有业务调用均经 `fw_app.c` 的 **7 条调用路径**：

| 路径 | 固定 `0ca5e6a9` 位置 | 用途 | 固定 `0ca5e6a9` 实测缺陷 | PF1 隔离候选整改 |
|---|---|---|---|---|
| P1 | `fw_app.c:89` (`flush_pending_persistence`) | 任务态冲刷 ISR 延期写 (`active=true`) | **先清 `persist_nv_flush_pending=false` 再调用写**，写失败或延期后丢弃 pending | 写返回 `HALO_OK` 后才清 pending；延期或 `HALO_ERR_IO` 保留 pending 重试 |
| P2 | `fw_app.c:280` (`task_poll_battery_and_thermal`) | 持久化/双槽损坏锁存恢复清除 (`active=false`) | `usbc_power_present \|\| (...)` **绕过湿水/硬件保护/`HW_SHED_N`/500 ms 驻留**；且先解 RAM 锁存再调 `!active` 写 NV | 合并为统一硬化恢复门禁（湿水/保护/`HW_SHED_N`/热关机/未知遥测均禁解除 + 必须 ≥500 ms 连续驻留 + **先安全写 NV `REC_CLEARED` 成功再解锁存**） |
| P3 | `fw_app.c:286` (`task_poll_battery_and_thermal`) | 运行态应急恢复清除 (`active=false`) | 经 `safe_for_flash` 中 `!active` **无条件绕过全部供电检查** | 纳入同一硬化恢复门禁与统一 `halo_fw_app_eval_nv_write_safety()` 准入 |
| P4 | `fw_app.c:302` (`task_poll_battery_and_thermal`) | 新进入或未落盘应急状态 (`active=true`) | 依赖弱条件 `USB \|\| !active \|\| VSYS>=3050` | 走统一 `halo_fw_app_eval_nv_write_safety()` |
| P5 | `fw_app.c:306` (`task_poll_battery_and_thermal`) | 延期后供电恢复重试 (`active=true`) | 私有弱条件 `USB \|\| VSYS>=3050`，与主门禁分裂 | 统一调用 `halo_fw_app_eval_nv_write_safety()` |
| P6 | `fw_app.c:385` (`halo_fw_app_init`) | 冷启动递增 `reset_boot_count` 重落盘 (`active=true`) | 刚上电 0 ms 未验稳定性且单电芯 3120 mV 即写 NV | 统一门禁：冷启动先落 RTC，待 ≥200 ms 连续稳定合格供电后再任务态落 NV |
| P7 | `fw_app.c:518` (`on_watchdog_or_sensor_fault`) | 看门狗/传感器故障落盘 (`active=true`) | 依赖弱条件；传感器故障时仍可能尝试写 NV | 统一门禁：ADC/I2C 故障标志置位时拒绝写 NV；4 节健康稳态看门狗正控制合法写入 |
| **附加 ISR 缺陷** | `fw_app.c:502-509` (`on_u2_int_n_irq`) | `U2_INT_N` GPIO34 中断处理 | **未设置 `in_isr_context=true`**，中断上下文内直接调 `task_poll_battery_and_thermal()` 触发 NV 写 | 补齐 `in_isr_context=true` 保护（保存/恢复 `prev_isr`），全部 3 个 ISR（RT/HW_SHED_N/U2_INT_N）NV 写调用严格为 0 |

### 1.2 次级 Flash 写子系统：双分区 OTA/DFU（只读审计，范围外登记）

- 位置：`dfu_mgr.c:68,123,166`（`ota_begin/ota_write_chunk/ota_commit`）与 `battery_mgr.c:1166-1174`（`halo_bat_is_safe_for_ota()`）。
- 审计发现：`halo_bat_is_safe_for_ota()` 仅在 `prepare` 阶段检查，且存在 `if (bm->usbc_power_present) return true;`（未校验 USB 电流与 `VSYS`）及未校验健康电芯数、`HW_SHED_N`、chunk 期间掉电重检等缺口。
- 处置：严格遵守本轮最小隔离补丁边界（仅改 `fw_app.h/fw_app.c`），将该次级缺口登记为 **`GAP-R1P-OTA-01` / `BLK-R1P-OTA-01`**，留待未来获批生产整改轮统一收口。

---

## 2. 固定 `0ca5e6a9` 上实跑复现的 5 项真实反例（`logs/pf1_0ca5e6a9_counterexamples.log`）

以下 5 项反例均直接针对**未修改的固定 `0ca5e6a9` 源码**原生 `gcc 13.3.0` 编译运行复现（退出码 `0`，`5/5 REPRODUCED`）：

1. **`CE-R1P-01`（单电芯 3120 mV 写 NV）**：仅 1 颗健康 `RB` 电芯、`vsys=3120 mV`、`usbc=0` -> `0ca5e6a9` 触发 `nv_writes=1`（而单电芯 `I_CL=38.1 mA` + `264 µF` 面临 `45–65 mA` Flash 写压降 >800 mV 掉电风险）。
2. **`CE-R1P-02`（`!active` 清除路径 0 供电写 NV）**：`healthy_cells=0`、`vsys=0 mV`、`usbc=0` -> 调用 `persist_emergency_state(app, false, 0)` 时因 `!active==true` 触发 `nv_writes_delta=1`。
3. **`CE-R1P-03`（不安全湿水 0 mA USB 写 NV + 假解除锁存）**：持久化应急重启后，注入 `wet=1`、`cells=0`、`vsys=0 mV`、`usbc.attached=true` 但 `max_current_ma=0 mA` -> `0ca5e6a9` 不仅写 NV（`nv_delta=2`），还直接把 `shed_state` 错解为 `NORMAL`、`persist_emerg_restored=0`。
4. **`CE-R1P-04`（双电芯欠压 + `HW_SHED_N` 有效 + 未知遥测写 NV）**：`cells=2`、`vsys=3120 mV`、`hw_shed=1`、`unk_mask=0x04` -> `0ca5e6a9` 仍触发 `nv_delta=1`。
5. **`CE-R1P-05`（pending 提前清除 + `U2_INT_N` 中断写 NV）**：
   - Part A：ISR 设 `persist_nv_flush_pending=1` 后，NV 写失败（`write_errs=1`），`0ca5e6a9` 已提前将 `persist_nv_flush_pending` 清为 `0`；
   - Part B：`halo_fw_app_on_u2_int_n_irq()` 未设 `in_isr_context=true`，中断内直接触发 `nv_writes_delta=1`。

---

## 3. PF1 统一 NV 安全准入合同与最小隔离补丁

最小补丁位于 [gap_r1o_02_nv_safety_minimal.patch](file:///d:/AI-AR眼镜/产品设计/AI眼镜/aiar-fw-02/firmware/docs/ic01_r1p/isolated_candidate/patches/gap_r1o_02_nv_safety_minimal.patch)（仅改 2 文件：`fw_app.h` `+29` 行，`fw_app.c` `+424/-73` 行；`git apply --check` 通过且与隔离副本逐字节一致）。

### 3.1 统一准入函数 `halo_fw_app_eval_nv_write_safety()`（全路径共用，无单条件旁路）

必须**同时满足**以下 4 层条件（任一不满足返回 `false` 并置位精确拒绝掩码 `HALO_NV_DENY_*`，**NV 写调用次数严格为 0**）：

1. **执行上下文与硬件安全层（不可被 USB、电芯数或 `!active` 绕过）**：
   - 非空句柄且 `!in_isr_context`；
   - `!wet_cutoff_left && !wet_cutoff_right`、`!any_hw_prot_tripped`、`!hw_shed_n_asserted && shed_state != HALO_SHED_STATE_HW_ACTIVE`、`thermal_state != HALO_THERM_SHUTDOWN`。
2. **已知有效遥测层（未知状态一律 fail-closed 拒绝写）**：
   - `persist_supply_polled == true`、`vsys_mv > 0`、`unknown_channel_mask == 0`、`!i2c_conflict_0x55`、`!abnormal_cell_voltage`、`consecutive_comm_or_sensor_faults == 0`、无 `ADC/I2C` 故障触发位。
3. **稳定可用供电 + 健康电芯 + 实际负载裕量层（候选取值，未冻结，待负责人 D08-B 裁决）**：
   - **电压下限提案**：`vsys_mv >= max(3450 mV, cfg->sw_recovery_voltage_mv)`（高于 `3200 mV` 软关断并留出 Flash 瞬态压降裕量）；
   - **连续稳定驻留提案**：供电与安全条件连续无抖动满足 `>= 200 ms`（任意电压跌落、USB 抖动或故障立即清零计时）；
   - **供电来源准入（`>=2` 电芯单独不充分、USB 单独不充分）**：
     - **电池路径**：`active_healthy_cell_count >= 2` 且 `!low_battery_latched`；
     - **USB 路径**：`hal->usbc.get_status() == HALO_OK` 且 `attached && pd_or_5v_present && max_current_ma >= 500 mA` 且 `active_healthy_cell_count >= 1`（因 ZYD HALO 4×BQ25170 位于电池上游，无无电池直通 `VSYS` 旁路，0 电芯 USB 不可验证稳定母线）；
   - **实际物理负载裕量提案**：按硬件实际基础电芯限流 `I_CL = 38 mA`（`RB/LB`）+ 可拆卸电芯保守 2C（`PACK-142: 62 mA`）或降额合格 USB 预算，扣除当前有效非 Flash 负载（`M0` 降载 `100 mW` / 未降载 `220 mW` / Wi-Fi `>=480 mW` / 光学高功率模式 + 电源树 `25 mW`），剩余裕量必须 `>= 215 mW`（ESP32-S3 Flash 写最坏 `~65 mA @ 3.3 V` 浪涌）。
     - 因此：**2 颗仅基础电芯 `RB+LB`（`76 mA`）** 在 `3.9 V` 下仅 `296 mW`，扣除 `125 mW` 后余量 `171 mW < 215 mW` -> **自动拒绝**；**3 节电芯叠加活跃 Wi-Fi** -> **自动拒绝**；**2 节含可拆卸 `RB+RR` 降载稳态 / 3–4 节空闲稳态 / 合格 500 mA USB + 健康电芯稳态** -> **合法正控制放行**。
4. **清除与防假解除机制**：
   - `active == true`：始终先写 RTC（`<1 µs`、零 Flash 功耗；诚实保留 `VDD=0 V` 掉电丢失限制），NV 写被拒或失败时保留 `persist_nv_flush_pending=true` 与故障计数，待供电稳定后自动重试；
   - `active == false`：先过同一 `halo_fw_app_eval_nv_write_safety()` 门禁，再**先写 NV `REC_CLEARED`**；若被拒或 `HALO_ERR_IO`，**绝不覆写 RTC 为 `REC_CLEARED`，绝不解除 `EMERGENCY_SHUTDOWN` / `safe_state_latched` / `persist_emerg_restored` / `persist_corrupt_detected`**，置 `persist_nv_clear_pending=true` 自动安全重试。

---

## 4. PF2 回归与目标编译实跑结果及证据分层

| 证据层级 | 实跑命令 / 工件 | 结果 | 边界说明 |
|---|---|---|---|
| **逻辑测试（主机替身）** | `PF2` 9 组回归 (`pf2_host_regression.log`) | **9/9 PASS**（全部不安全工况 NV 调用 = `0`；合法正控制按合同写入并保持安全状态） | 仅逻辑验证，非真实 Flash 掉电 |
| **继承核心回归** | `test_fw_core.c` (`pf2_host_regression.log`) | **19/19 PASS**（零退化） | 同上 |
| **历史测试差异核查** | `test_ic01_r1e_regression.c` / `test_ic01_r1h_remediation.c` | 仅在 `R1F-T06:318` 与 `R1H-T04:333` 处触发预期差异（该两行旧断言在 GAP-R1O-02 发现前要求 1 节 `3150 mV` 写 NV，现已被正确拦截为 `0` 次写入）；其余全部历史用例无退化 | 真实记录，不删改历史测试 |
| **最小补丁应用核验** | `git apply --check` (`pf2_patch_apply_check.log`) | **PASS**（2 文件，字节一致性 100%） | 基于固定 `0ca5e6a9` |
| **ESP32-S3 目标核心编译** | `xtensa-esp32s3-elf-gcc 16.2.0` (`pf2_esp32s3_target_compile.log`) | **PASS**（ELF32 小端 Xtensa LX7，`exit_code=0`，0 警告；`fw_app.o` `.text` `3981 -> 5458 B`（`+1477 B`），`.data/+0 B`，`.bss/+0 B`） | 仅独立核心 ELF，非全量 ESP-IDF 镜像 |
| **完整 ESP-IDF 烧录镜像** | `idf.py` | **BLOCKED**（本地无 ESP-IDF SDK） | 未链接真实 NVS/FreeRTOS 分区 |
| **实体 Flash / EVT 实测** | 实物板卡测试 | **BLOCKED / NOT_RUN** | 无实体 EVT 板卡 |
