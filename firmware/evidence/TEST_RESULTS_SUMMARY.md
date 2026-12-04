# ZYD HALO FW-02 本地构建与自动化验证结果摘要（`INT-02-CR01-R5-R6-R3-IC01`）

- **执行时间（UTC）**：`2026-12-04T15:36:46Z`
- **中央管理基线**：`main` @ `81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **工作分支**：`agent/fw-02`（候选 PR #12，未合并 `main`）
- **本地环境**：Windows 11 + Python 3.14.6 + WSL2 Ubuntu-24.04（`gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`）
- **统一执行入口**：`python firmware/tools/build_and_test.py`
- **原始机读报告**：`firmware/evidence/local_verification_report.json`
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**；严格区分主机/模拟验证（`PASS`）、目标 MCU/实板物理验证（`BLOCKED`）与 `IC01-3` SNAP-1 依赖等待（`WAIT_INPUT`）。

---

## 分层验证结果总览

| 验证层级 | 命令 / 工具 | 退出码 | 状态 | 结果与覆盖说明 |
|---|---|---:|---|---|
| **Tier 1：主机 C11 严格构建** | `make clean all` (`gcc 13.3.0 -std=c11 -Wall -Wextra -Werror -Wpedantic -O2`) | `0` | **`PASS`** | 13 个 C11 源文件（含新增 R6-R3 ECO 候选未冻结 BSP 与 `proto_err_name()` 47 码对齐修复）**0 告警 / 0 错误**，产出 `libzyd_halo_fw_core.a`、`zyd_halo_host_tests`、`zyd_halo_fw_sim` |
| **Tier 2：C11 主机单元测试与故障注入** | `./build/zyd_halo_host_tests` | `0` | **`PASS`** | **12/12 PASS**：涵盖原 11 项全量用例 + 新增第 12 项 `test_r6r3_eco_candidate_bsp_and_router_alignment`（验证 `00_MASTER @ 79af0b6` 双总线 `I2C0/I2C1`、`BMI270 3.3V`、`TUSB320L` standalone I2C 拦截、`pins_frozen=false` 刷写保护） |
| **Tier 3：C11 与协议规范错误码 100% 一致性审计** | `_verify_c11_spec_error_code_parity()` | `0` | **`PASS`** | **47/47 完全匹配**（`code`、`name`、`retryable` 三维 100% 逐项对齐 `DEVICE_PROTOCOL.json v1.1.0`，0 缺失、0 私有漂移码；本轮已根除原 `1406/1607/1609` 错配、`1407/1408` 私有码与 `1508/1511` `retryable` 差异） |
| **Tier 4：C11 编译产物共享协议向量** | `python3 firmware/tests/run_c11_protocol_vectors.py` → `zyd_halo_fw_sim` | `0` | **`PASS`** | **18/18 PASS**：全部 12 组 `v1.0.0` 回归向量（`TV-01..TV-12`）+ 6 组 `v1.1.0` 新增向量（`TV-13..TV-18`）100% 一致通过 |
| **Tier 5：Python 模拟眼镜设备套件** | `python3 interfaces/device_protocol/tests/run_protocol_tests.py` | `0` | **`PASS`** | **`v1.1.0` Schema PASS**（25 操作、47 错误码、16 故障码、`usbc_physical_transport_verified=false`）+ **18/18 共享向量 PASS** + **Wi-Fi 媒体 E2E PASS**（24,576 B Range/ETag/DELETE、`Origin` 403、越界 `Range` 416、Wi-Fi PCM 音频流、3,328 B OTA 分片与 SHA-256 提交、BLE 断连 Token 即时 401 撤权） |
| **Tier 6A：跨窗口 `SW-01` (`v1.0.0`) 回归 E2E** | `python3 firmware/tests/run_sw01_e2e_compat.py`（只读加载 `SW-01 @ d53a5c2cc2`） | `0` | **`PASS`** | 未修改 `SW-01` 客户端直连 `FW-02 v1.1.0` 实况模拟器全流程通过（epoch `1 -> 3`） |
| **Tier 6B：跨窗口 `03_SW` (`SW-02 @ 25aa20bb`) IC01 实况联调 E2E** | `python3 firmware/tests/run_sw02_e2e_compat.py`（只读加载 `SW-02 @ 25aa20bb15`） | `0` | **`PASS`** | **Suite A（未修改 `SW-02` `Fw01ProtocolPort` `v1.0.0` 模式）PASS**：4 电池解析、`82%`、心跳、语音/AI、降级遥测加性兼容、断连重连 epoch `1 -> 3`；**Suite B（`SW-02` 真实 `Fw01WireClient` 协商 `v1.1.0`）PASS**：DFU `1605` 乱序与 SHA-256 提交、音频 `1511/1509/1510`、I2C/BMI270 故障码 `2011/2012/2013` |
| **Tier 7：目标 MCU (ESP32-S3) 交叉编译** | `command -v idf.py` / `xtensa-esp32s3-elf-gcc` | N/A | **`BLOCKED`** | 主机与 WSL2 均未安装 ESP-IDF / `xtensa-esp32s3-elf-gcc`；且 `contracts/HARDWARE_INTERFACE.json` 尚未冻结（`pins_frozen=false`） |
| **Tier 8：实机板级与 USB-C 物理传输测试** | EVT 硬件在环 | N/A | **`BLOCKED`** | 无 EVT 实体样板（`NOT FROZEN / NOT FOR FAB`）；`00_MASTER @ 79af0b6` 候选板存在 `F1..F5` 5 项 PCB 网表缺陷；`usbc_physical_transport_verified = false` |
| **Tier 9：`IC01-3` SNAP-1 增量回归** | 依赖上游 `00_MASTER` 发布 `SNAP-1` | N/A | **`WAIT_INPUT`** | `WAIT_SNAP1_BASELINE_LOCK_AND_HARDWARE_INTERFACE`：当前 `00_MASTER @ 79af0b6` 状态为 `ECO_STAGED_NOT_SNAP1`，尚未发布 `SNAP-1` |
