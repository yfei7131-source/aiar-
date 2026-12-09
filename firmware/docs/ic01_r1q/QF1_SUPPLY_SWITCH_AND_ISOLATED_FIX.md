# IC01-R1-Q (QF1)｜R1P-GPT-FW-01 供电来源切换、稳定计时与 USB 有效路径反例复现及最小隔离整改

> **治理声明**：`NOT FROZEN / NOT FOR FAB / ISOLATED CANDIDATE NOT DEPLOYED`  
> 唯一授权写入目录：`firmware/docs/ic01_r1q/`。固定生产基线 `0ca5e6a9` 与历史 R1-P 目录 `firmware/docs/ic01_r1p/` **全程零改动**。  
> 所有数值门槛（`3450 mV`、`500 mA`、`200 ms`、`250 ms`、`>=2 次轮询`、`215 mW`）均为**未冻结工程提案**，宿主测试仅验证逻辑，不冒充实体 Flash 掉电或 EVT 实测（`NOT_RUN`）。

---

## 1. 在重建后的未修改 R1-P（`be07d18d`）上实跑复现的 6 项真实反例

先由固定 `0ca5e6a9` 应用固定 R1-P 补丁（Blob `1481744f...`）重建并验证逐字节一致（`R1P_RECONSTRUCT_FROM_0CA5_BYTE_PARITY=PASS`），随后运行 `test_qf1_r1p_counterexamples.c`（`logs/qf1_r1p_counterexamples.log`，原生 `gcc 13.3.0`，`exit_code=0`，**6/6 REPRODUCED**）：

| 反例 ID | 故障场景 | R1-P（`be07d18d`）实测错误行为 | 物理/安全风险 |
|---|---|---|---|
| `CE-R1Q-01` | 4 节健康电芯稳定 300 ms -> 跌落至 1 节电芯 + 新插 500 mA USB（USB 0 ms 驻留） | `since_before=1000 -> since_after=1000`, `admitted=1` | 新接入 USB 继承旧电池稳定计时，0 ms 立即允许写 Flash |
| `CE-R1Q-02` | 稳定 USB + 1 电芯 -> 拔除 USB 切换为 3 节电芯（电池 0 ms 驻留） | `since_before=1000 -> since_after=1000`, `admitted=1` | 拔线瞬态继承旧 USB 计时，未重测新供电稳定期 |
| `CE-R1Q-03` | USB 电流协商值变化（500 mA -> 1500 mA）或会话变更 | `since_before=1000 -> since_after=1000`, `admitted=1` | 供电重协商/重插瞬态未清零稳定计时 |
| `CE-R1Q-04` | 健康电芯拓扑突变（4 节 -> 2 节 `RB+RR`，`hotswap_event_edge=1`） | `since_before=1000 -> since_after=1000`, `admitted=1` | 热插拔跌落瞬态直接允许 Flash 写入 |
| `CE-R1Q-05` | (A) 单次采样后停轮询、时钟跳 +500 ms；(B) 时钟倒退 `now_ms < last_poll_ms` | `stale_single_poll_admitted=1`, `clock_regressed_admitted=1` | 过期单次样本或时钟回绕误判为持续稳定 |
| `CE-R1Q-06` | **1 节基础电芯（`RB` 限流 `38.1 mA` -> 136 mW @ 3.6 V）+ 500 mA USB + 活跃 Wi-Fi（480 mW）** | `admitted=1`, `nv_delta=1`（因 R1-P 按 `500 mA * 5 V * 60% = 1500 mW` 虚增 `supply_cap_mw`） | ZYD HALO 4×`BQ25170` 在电池与理想二极管限流器**上游**，无 `VBUS->VSYS` 直通旁路；单基础支路仍受 `38.1 mA` 硬限流，直接拉垮 `VSYS` |

---

## 2. R1-Q 最小隔离整改（2 文件增量：`fw_app.h` + `fw_app.c`）

提供两份可独立 `git apply --check` 的精确补丁（均已验证 100% 字节一致性，见 `logs/qf1_patch_and_parity_check.log`）：
- **完整隔离补丁（相对 `0ca5e6a9`）**：`isolated_candidate/patches/r1q_fw_nv_safety_minimal.patch`（`fw_app.h` `+44`，`fw_app.c` `+541/-87`）
- **增量隔离补丁（相对 R1-P `be07d18d`）**：`isolated_candidate/patches/r1p_to_r1q_incremental.patch`（`fw_app.h` `+31/-`，`fw_app.c` `+227/-109`）

### 核心整改点
1. **稳定计时严格绑定来源指纹与拓扑**：追踪 `(source_mode, healthy_cell_mask[4-bit], usb_session_id, usb_max_current_ma, !hotswap_event_edge)`，任意来源切换、电芯增减/替换、USB 重插/重协商、或 RT/`HW_SHED_N` 中断立即清零计时与 `poll_count`，拒绝码置位 `HALO_NV_DENY_SOURCE_CHANGED | HALO_NV_DENY_SUPPLY_UNSTABLE`。
2. **单调时钟与连续多采样防呆**：记录 `persist_last_poll_ms` 与 `persist_stable_poll_count`，任何时钟回绕/倒退（`now_ms < persist_last_poll_ms`）或超期未采样（`> 250 ms` 提案）或连续样本不足（`< 2 次` 提案）一律 fail-closed 拒绝，置位 `HALO_NV_DENY_TIME_ANOMALY`。
3. **移除未验证 `1500 mW` USB 直通高估**：严格按实际健康电池支路对 `VSYS` 的物理能力估算（`RB/LB` 基础支路按硬件 `38 mA` 限流；`RR/LR` 可拆卸支路按保守 2C 提案），不以 USB 协商值虚增 `VSYS` 能力；`< 2` 节健康电芯叠加 USB 明确拒写并置位 `HALO_NV_DENY_USB_PATH_UNVERIFIED | HALO_NV_DENY_INSUFFICIENT_CELLS | HALO_NV_DENY_INSUFFICIENT_MARGIN`；同时 2 节仅基础电芯（`RB+LB = 76 mA`，296 mW < 340 mW）亦被拒绝，与 R1-P `P04` 215 mW 双电池 Route B `1.055 V` 崩溃风险保持一致。
4. **合法正控制保持通行**：3–4 节健康电芯稳态、2 节含可拆卸 `RB+RR` 降载稳态、合格 `500 mA` USB + 2–4 节健康电芯稳态（满足 `>=200 ms` 且 `>=2` 次连续单调采样、无硬件/遥测故障）按合同正常落盘并维持原安全状态。

---

## 3. 回归与历史失败保留记录（`logs/qf1_r1q_host_regression.log`）

| 套件 | 实跑结果 | 说明 |
|---|---|---|
| `test_qf1_r1q_regression.c`（R1-Q 6 组全场景） | **6/6 PASS** | 全部不安全/切换/时钟异常/单电芯+USB 工况 NV 调用严格 = `0`；合法正控制通过 |
| 未修改 R1-P `test_pf2_nv_admission_regression.c` | **8/9 PASS，1 处预期失败** | 仅在 `PF2-T04:319`（R1-P 旧正控制假设 `1 基础电芯 + 500 mA USB` 具有 `1500 mW` 直通）按预期被拦截，反向实证 `CE-R1Q-06` 整改生效 |
| 继承核心套件 `test_fw_core.c` | **19/19 PASS** | 零退化 |
| 未修改历史 `test_ic01_r1e_regression.c` | **5/6 PASS，保留 `R1F-T06:318` 失败** | 保留旧 1 节 `3150 mV` 写 NV 断言失败，不删改抹平 |
| 未修改历史 `test_ic01_r1h_remediation.c` | **保留 `R1H-T04:333` 失败** | 保留旧 1 节 `3150 mV` flush NV 断言失败，不删改抹平 |
| `xtensa-esp32s3-elf-gcc 16.2.0` 目标核心 ELF | **PASS**（`exit_code=0`） | `fw_app.o` `.text`：`3981 B (0ca5)` -> `5458 B (R1-P)` -> `6101 B (R1-Q)`（增量 `+643 B`，`.data/.bss` 均为 `0 B`） |
| 完整 ESP-IDF 镜像 / 实体 Flash / EVT | **BLOCKED / NOT_RUN** | 本地无 `idf.py`、无实体板卡 |
