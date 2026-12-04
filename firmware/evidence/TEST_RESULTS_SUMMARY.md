# ZYD HALO FW-02 本地构建与自动化验证结果摘要（`INT-02-CR01-R5-R6-R3`）

- **执行时间（UTC）**：`2026-12-04T13:31:08Z`
- **工作分支**：`agent/fw-02`（基线 `main @ f5246ac7ec02c99c6141a1f518358347410feaa0`）
- **本地环境**：Windows 11 + Python 3.14.6 + WSL2 Ubuntu-24.04（`gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`）
- **统一执行入口**：`python firmware/tools/build_and_test.py`
- **原始机读报告**：`firmware/evidence/local_verification_report.json`
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**；严格区分主机/模拟验证（`PASS`）与目标 MCU 交叉编译/实板及 USB-C 物理测试（`BLOCKED`）。

---

## 分层验证结果总览

| 验证层级 | 命令 / 工具 | 退出码 | 状态 | 结果与覆盖说明 |
|---|---|---:|---|---|
| **Tier 1：主机 C11 严格构建** | `make clean all` (`gcc 13.3.0 -std=c11 -Wall -Wextra -Werror -Wpedantic -O2`) | `0` | **`PASS`** | 13 个 C11 源文件（含新增 `i2c_router.c`、`dfu_mgr.c`）**0 告警 / 0 错误**，产出 `libzyd_halo_fw_core.a`、`zyd_halo_host_tests`、`zyd_halo_fw_sim` |
| **Tier 2：C11 主机单元测试与故障注入** | `./build/zyd_halo_host_tests` | `0` | **`PASS`** | **11/11 PASS**：RFC4231 SHA-256/HMAC KAT、未冻结 BSP 校验与 ESP32-S3 保护、**I2C 双总线/TCA9543A 路由与单总线 `0x55` 冲突拦截 + `BMI270` 电平/CHIP_ID 启动守卫**、优先级事件队列、调度器/看门狗、全生命周期 FSM、四电池热插拔与 3.20 V/3.45 V 迟滞、**四电池 `UNAVAILABLE`/`ESTIMATED` 诚实可观测性与故障码 `2011/2012/2013`**、6 温区与 A1 功率门控、**双槽 DFU 乱序拦截 `1605` + 真实增量 SHA-256 校验与 `FAILED_RECOVERED` 回滚保持**、综合硬件保护/湿态/I2C NACK/BLE 断连故障注入 |
| **Tier 3：C11 编译产物共享协议向量** | `python3 firmware/tests/run_c11_protocol_vectors.py` → `zyd_halo_fw_sim` | `0` | **`PASS`** | **18/18 PASS**：全部 12 组 `v1.0.0` 回归向量（`TV-01..TV-12`）+ 6 组 `v1.1.0` 新增向量（`TV-13..TV-18`）100% 一致通过 |
| **Tier 4：Python 模拟眼镜设备套件** | `python3 interfaces/device_protocol/tests/run_protocol_tests.py` | `0` | **`PASS`** | **`v1.1.0` Schema PASS**（25 操作、47 错误码、16 故障码、`usbc_physical_transport_verified=false`）+ **18/18 共享向量 PASS** + **Wi-Fi 媒体 E2E PASS**（24,576 B Range/ETag/DELETE、`Origin` 403、越界 `Range` 416、Wi-Fi PCM 音频流、3,328 B OTA 分片与 SHA-256 提交、BLE 断连 Token 即时 401 撤权） |
| **Tier 5：跨窗口 `03_SW` (`SW-01`) 兼容 E2E** | `python3 firmware/tests/run_sw01_e2e_compat.py`（只读加载 `SW-01 @ d53a5c2cc2`） | `0` | **`PASS`** | 未修改 `SW-01` 的真实 `Fw01ProtocolPort`（`v1.0.0` 客户端）直连 `FW-02 v1.1.0` 实况模拟器，完整跑通 `discovery -> hello(1.0.0) -> HMAC auth -> device.status.get(82%) -> button/voice BLE opus_16k -> ai.result.deliver(audio_tts) -> disconnect -> reconnect(epoch 1->3)`，异步 `event.button.pressed` 与 `event.ai.playback_done` 均收到 |
| **Tier 6：目标 MCU (ESP32-S3) 交叉编译** | `command -v idf.py` / `xtensa-esp32s3-elf-gcc` | N/A | **`BLOCKED`** | 主机与 WSL2 均未安装 ESP-IDF / `xtensa-esp32s3-elf-gcc`；且 `WAIT_contracts_HARDWARE_INTERFACE` 未发布，MCU 型号与引脚未冻结 |
| **Tier 7：实机板级与 USB-C 物理传输测试** | EVT 硬件在环 | N/A | **`BLOCKED`** | 当前无 EVT 实体样板（`NOT FROZEN / NOT FOR FAB`），R2 网表 `J_TAIL_3` 未接 `TUSB320L` I2C、`BMI270` 1.8V/3.3V 电平 ECO 待执行，`usbc_physical_transport_verified = false` |
