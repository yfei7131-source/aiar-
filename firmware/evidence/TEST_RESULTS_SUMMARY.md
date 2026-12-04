# ZYD HALO FW-01 本地构建与自动化测试结果摘要

- **执行时间（UTC）**：`2026-12-04T08:10:03Z`
- **本地环境**：Windows 11 + Python 3.14.6 + WSL2 Ubuntu-24.04 (`gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0`)
- **执行入口**：`python firmware/tools/build_and_test.py`
- **原始机读报告**：`firmware/evidence/local_verification_report.json`
- **诚实边界声明**：**当前无实体开发板，硬件尚未冻结（NOT FROZEN）**；本次验证覆盖主机侧 C11 固件核心构建、Mock HAL 单元测试、故障注入与双端协议一致性测试，**不宣称任何真实器件驱动已在实体硬件上通过**。

---

## 实际执行结果总览

| 验证阶段 | 工具/目标 | 退出码 | 结果统计 | 覆盖内容 |
|---|---|---:|---|---|
| **1. C11 固件核心严格构建** | `gcc 13.3.0` (`-std=c11 -Wall -Wextra -Werror -Wpedantic -O2`) | `0` | **0 告警 / 0 错误** | 11 个 C11 核心源文件 + `libzyd_halo_fw_core.a` + `zyd_halo_host_tests` + `zyd_halo_fw_sim` |
| **2. C11 主机单元与故障注入测试** | `./build/zyd_halo_host_tests` | `0` | **8/8 PASS** | SHA-256/HMAC RFC4231 KAT、未冻结 BSP 校验与 ESP32-S3 保护拦截、优先级事件队列与溢出计数、调度器与看门狗、全生命周期 FSM 与故障锁存、四电池热插拔连续供电与 3.20V/3.45V 迟滞、6 温区温控与 `OPT_DET`/`EXT_ID` A1 功率门控、故障注入（JEITA 停充 / `BQ29700` 硬件保护 / 湿态切断 / I2C NACK / BLE 断连撤权 / 1s 按键撤权 / 双区 OTA 确认） |
| **3. C11 编译产物共享协议向量校验** | `run_c11_protocol_vectors.py` → `zyd_halo_fw_sim` | `0` | **12/12 PASS** | `TV-01` 至 `TV-12` 全部共享协议测试向量直接注入 C11 编译产物逐项断言通过 |
| **4. Python 模拟眼镜设备协议套件** | `interfaces/device_protocol/tests/run_protocol_tests.py` | `0` | **Schema PASS + 12/12 向量 PASS + Wi-Fi 端到端 PASS** | 22 个协议操作与 39 个错误码结构核验、BLE 控制与 Wi-Fi 媒体通道分离校验（拒绝 BLE 原始 PCM 256kbps）、24,576 B 多分片 JPEG Range 拉取与 SHA-256 ETag 校验、`Origin` 403 / 非法 `Range` 416 / `DELETE` 204、Wi-Fi PCM 音频流与 OTA 分片校验、BLE 断连即时撤权（Wi-Fi Token 401） |
