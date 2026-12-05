# ZYD HALO FW-02 本地构建、ESP32-S3 交叉编译与安全回归摘要（`IC01-R1-C-VERIFY-02`）

- **任务编号**：`IC01-R1-C-VERIFY-02`（窗口：`02-嵌入式固件-FW`）
- **中央管理基线**：`main` @ `c07bf949cba802f962a12e9d8d50810e81f4612f`
- **唯一 MASTER 固定输入**：`8e0a2cee97a2b8948fa9090ac93d2801814a4d3d`
- **工作分支**：`agent/fw-02`（起始 HEAD：`77ff499434d67cc8094db820ef6042b7a71ef368`，候选 PR `#12` 保持 `OPEN`）
- **主机工具链**：Windows 11 + Python 3.14.6 + WSL2 Ubuntu-24.04（`gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`）
- **目标 MCU 工具链**：**`xtensa-esp-elf-gcc (crosstool-NG esp-16.2.0_20261109) 16.2.0`** + `GNU size 2.47.20260726`
- **统一执行入口**：`python firmware/tools/build_and_test.py`
- **原始证据文件**：`firmware/evidence/local_verification_report.json`、`firmware/evidence/esp32s3_target_build_log.txt`、`firmware/evidence/esp32s3_target/`
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**；所有功率/时间阈值均为待批候选；主机模拟、理论延迟与交叉编译**均不能代替实体目标板卡实时性能测试**。

---

## 分层验证结果总览

| 验证层级 | 命令 / 工具 | 退出码 | 状态 | 结果与覆盖说明 |
|---|---|---:|---|---|
| **Tier 1：主机 C11 严格构建** | `make clean all` (`gcc 13.3.0 -std=c11 -Wall -Wextra -Werror -Wpedantic -O2`) | `0` | **`PASS`** | 全部 C11 核心/BSP/驱动源码 **0 告警 / 0 错误** |
| **Tier 2：C11 主机单元测试与故障注入** | `./build/zyd_halo_host_tests` | `0` | **`PASS`** | **16/16 PASS**：完整复用 13/13 历史用例 + 新增 3 项 `IC01-R1-C` 专项测试（`8e0a2cee` 真实引脚映射与 `PACK-142` 保守 `400 mW` 拒绝 `450/480 mW`；4→3→2→1 电池实时降级与湿水 IRQ 快速切载；I2C 异常 / ADC 传感器故障 / 看门狗异常安全降级与受控关机） |
| **Tier 3：C11 与协议规范错误码一致性** | `_verify_c11_spec_error_code_parity()` | `0` | **`PASS`** | **47/47 PASS**（100% 匹配 `DEVICE_PROTOCOL.json v1.1.0`） |
| **Tier 4：C11 编译产物共享协议向量** | `run_c11_protocol_vectors.py` → `zyd_halo_fw_sim` | `0` | **`PASS`** | **18/18 PASS**（`TV-01..TV-18`） |
| **Tier 5：Python 模拟眼镜设备套件** | `interfaces/device_protocol/tests/run_protocol_tests.py` | `0` | **`PASS`** | Schema + **18/18 PASS** + Wi-Fi Media / OTA E2E PASS |
| **Tier 6：跨窗口 `SW-01` & `SW-02` 兼容 E2E** | `run_sw01_e2e_compat.py` + `run_sw02_e2e_compat.py` | `0` | **`PASS`** | APP `v0.2.1` 与协议 `v1.1.0` 零破坏兼容，`03_SW` 保持暂停 |
| **Tier 7：ESP32-S3 核心目标交叉编译（真实 Xtensa LX7）** | `make esp32s3-target` (`xtensa-esp32s3-elf-gcc 16.2.0 -Os -mlongcalls -Werror`) | `0` | **`PASS`** | 编译全部 12 个核心固件模块为真实 `Tensilica Xtensa` ELF32 静态库与可执行目标 ELF（`libzyd_halo_fw_core_esp32s3.a`：`text=41,043 B / data=0 / bss=38,912 B`；`zyd_halo_fw_esp32s3_core.elf`：`text=3,323 B / data=16 B / bss=688 B`），且真实捕获并修复了 `protocol_engine.c:380` 的 `-Werror=format-truncation` 缺陷 |
| **Tier 8：完整 ESP-IDF FreeRTOS/Wi-Fi 应用镜像构建** | `idf.py build` | N/A | **`BLOCKED`** | 本地未安装完整 ESP-IDF SDK，且硬件存在 `FW02-R1C-D01/D02` 阻断，引脚未冻结 |
| **Tier 9：双电池 `0.5 ms` 纯软件实时响应评估** | ESP32-S3 WCET 分析 | N/A | **`REWORK_HW_ASSIST_REQUIRED`** | 并发 Wi-Fi TX (`1.5–8.0 ms`)、`I2C0` 竞争 (`1.5–10 ms`)、硬接 `SD_MODE` (`1–2 ms`) 与 Flash 写 (`0.2–1.5 ms`) 导致纯软件最坏响应 `2.5–12.0 ms`，不可保证 `<= 0.5 ms`，已提交 `ECO-FW02-RT-01..04` |
| **Tier 10：实体目标板实时性能与 USB-C 物理测试** | EVT 实体板卡在环 | N/A | **`BLOCKED`** | 无实体 EVT 样板，`usbc_physical_transport_verified = false` |
| **Tier 11：`8e0a2cee` 硬件接口签认门禁** | 审计 `00_MASTER @ 8e0a2cee` | N/A | **`REWORK`** | 历史 `M02/M03/M05/M06/M07/M08/M09/M10` 闭环，但存在 2 项 `CRITICAL`（`D01` `PCB3:U35 Pin6/10` 接错、`D02` 合同与网表 `U1` 引脚矛盾）+ 1 项 `HIGH`（`D03` 硬件快速保护缺口）+ 1 项 `MEDIUM`（`D04` `PACK-142 400/450 mW` 文本矛盾） |
