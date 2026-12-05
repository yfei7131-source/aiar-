# ZYD HALO FW-02 本地构建、回归与目标编译探针摘要（`IC01-R1-B-02`）

- **执行时间（UTC）**：`2026-12-05T07:32:22Z`
- **中央管理基线**：`main` @ `463ca538407612e8be88fa1afe76e46fcd3cb837`
- **唯一 MASTER 输入**：`ab28e60cec9fb773c69b2308f06a00530b010cae`
- **工作分支**：`agent/fw-02`（候选 PR `#12` 保持 `OPEN`）
- **本地环境**：Windows 11 + Python 3.14.6 + WSL2 Ubuntu-24.04（`gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`）
- **统一执行入口**：`python firmware/tools/build_and_test.py`
- **原始机读报告**：`firmware/evidence/local_verification_report.json`
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**；严禁伪造 ESP32-S3 目标编译或实体板卡通过。

---

## 分层验证结果总览

| 验证层级 | 命令 / 工具 | 退出码 | 状态 | 结果与覆盖说明 |
|---|---|---:|---|---|
| **Tier 1：主机 C11 严格构建** | `make clean all` (`gcc 13.3.0 -std=c11 -Wall -Wextra -Werror -Wpedantic -O2`) | `0` | **`PASS`** | 13 个 C11 源文件（含 IC01-R1 最小 ECO/D09 增量适配）**0 告警 / 0 错误** |
| **Tier 2：C11 主机单元测试与故障注入** | `./build/zyd_halo_host_tests` | `0` | **`PASS`** | **13/13 PASS**：复用全部原有 12/12 用例 + 新增第 13 项 `test_ic01_r1_eco_adc_ntc_and_d09_power_adaptation`（验证 `ab28e60` 未冻结 BSP、`1M/1M` ADC1 换算、`NCP15XH103F03RC B=3380K` 皮肤 NTC 查表精度、`charger_stat_ce_routed=false` 诚实上报与 D09 边充边用热降载） |
| **Tier 3：C11 与协议规范错误码一致性** | `_verify_c11_spec_error_code_parity()` | `0` | **`PASS`** | **47/47 PASS**（`code`/`name`/`retryable` 100% 匹配 `DEVICE_PROTOCOL.json v1.1.0`） |
| **Tier 4：C11 编译产物共享协议向量** | `python3 firmware/tests/run_c11_protocol_vectors.py` → `zyd_halo_fw_sim` | `0` | **`PASS`** | **18/18 PASS**（`TV-01..TV-18`） |
| **Tier 5：Python 模拟眼镜设备套件** | `python3 interfaces/device_protocol/tests/run_protocol_tests.py` | `0` | **`PASS`** | Schema（25 操作/47 错误码/16 故障码）+ **18/18 PASS** + Wi-Fi Media (24,576 B) / OTA (3,328 B) E2E PASS |
| **Tier 6：跨窗口 `SW-01` & `SW-02` 兼容 E2E** | `run_sw01_e2e_compat.py` + `run_sw02_e2e_compat.py` | `0` | **`PASS`** | `SW-01` (`v1.0.0`) + `SW-02` Suite A (`v1.0.0`) & Suite B (`v1.1.0`) 全部通过 |
| **Tier 7：`IC01-R1` 交付物与协议零漂移校验** | `_verify_ic01_r1_deliverables()` | `0` | **`PASS`** | 4 份交付文件结构完整，4 份核心 `v1.1.0` 协议资产 SHA-256 零变动（`03_SW` 保持暂停） |
| **Tier 8：目标 MCU (`ESP32-S3`) 交叉编译** | `where.exe` / `wsl command -v idf.py xtensa-esp32s3-elf-gcc` | N/A | **`BLOCKED`** | 本地 Windows 与 WSL2 均未安装 ESP-IDF / `xtensa-esp32s3-elf-gcc`；且 `U1` 物理引脚尚未重映射（`pins_frozen=false`） |
| **Tier 9：实机板级与 USB-C 物理测试** | EVT 硬件在环 | N/A | **`BLOCKED`** | 无 EVT 实体样板，`usbc_physical_transport_verified = false` |
| **Tier 10：`IC01-R1` 硬件接口签认门禁** | 审计 `00_MASTER @ ab28e60c` | N/A | **`REWORK`** | 发现 4 项 `CRITICAL` + 4 项 `HIGH` 实证缺陷（`FW02-R1-M01..M08`），待 `00_MASTER` 整改后复验 |
