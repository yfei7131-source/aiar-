# ZYD HALO A0 固件核心（`firmware/`）— FW-02 (`INT-02-CR01-R5-R6-R3`)

- **负责人**：`02_FW`（FW-02 固件与硬件适配，继承自 FW-01 @ `d1ba1449fa435f36ee101dd908352f36471622d5`）
- **独立分支**：`agent/fw-02`（基于 `main @ f5246ac7ec02c99c6141a1f518358347410feaa0`，候选 PR，**不自动合并 `main`**）
- **通信协议唯一来源**：`interfaces/device_protocol/DEVICE_PROTOCOL.json`（`v1.1.0`，100% 向后兼容 `v1.0.0` / `SW-01`）
- **治理红线声明**：**`NOT FROZEN / NOT FOR FAB`**。所有未冻结主控候选（`ESP32-S3FH4R2` vs `ESP32-S3-PICO-1-N8R2` vs `ESP32-S3-PICO-1-N8R8`）、GPIO 引脚、I2C 双总线/多路复用拓扑、`BMI270` 电平转换 ECO 与 USB-C 物理传输均未冻结或未实机验证；**不宣称真实硬件驱动、目标 MCU 交叉编译或 USB-C 物理传输已通过实板验证**。

---

## 1. 模块架构（FW-02 升级总览）

```text
firmware/
├── Makefile                    # 严格 C11 (-Wall -Wextra -Werror -Wpedantic) 本地构建入口
├── CMakeLists.txt              # CMake 构建入口（兼容 Host / 未来 ESP-IDF 组件接入）
├── tools/build_and_test.py     # 一键构建 + C11 单元/故障注入 + 18向量双端校验 + SW-01 跨窗口 E2E + MCU/实板诚实门禁探测
├── include/halo/
│   ├── hal/
│   │   ├── hal_types.h         # 统一错误码（含 I2C 0x55 冲突、电平不匹配、DFU 乱序）、可观测性枚举与故障码 2001..2016
│   │   ├── hal_interfaces.h    # 与硬件解耦的 HAL vtable（时间/GPIO/I2C/ADC/四电池硬件感知+可观测性/音频/相机/无线/USB-C维护）
│   │   └── hal_i2c_router.h    # I2C 逻辑器件路由抽象（支持 I2C0/I2C1 双总线与 TCA9543A 多路复用，内置 0x55 冲突与 BMI270 电平保护）
│   ├── bsp/bsp_board_config.h  # 可配置板级配置（未冻结引脚统一 -1，bmi270_vddio_matched=false，usbc_physical_transport_verified=false）
│   ├── core/                   # FSM、四电池可观测性管理、6温区功耗温控、安全双槽 DFU(真实增量SHA-256)、优先级事件队列、调度器、v1.1.0协议引擎
│   └── drivers/mock/           # Host Mock HAL 与可观测性/I2C/音频反压故障注入接口
├── src/
│   ├── bsp/bsp_profiles.c      # Mock / S3FH4R2+PACK142 / S3PICO-N8R2+PACK149 / S3PICO-N8R8+PACK149 候选配置表
│   ├── core/                   # 零动态堆分配 (malloc-free) 嵌入式 C11 核心（含新增 dfu_mgr.c）
│   ├── drivers/i2c/i2c_router.c # 双总线 / TCA9543A 路由实现与冲突检测
│   ├── drivers/mock/           # 确定性主机仿真与故障注入驱动
│   ├── drivers/esp32s3_stub/   # 受保护的 ESP-IDF 适配骨架（含 BMI270 电平/CHIP_ID 保护，未冻结时强制返回 HALO_ERR_HW_UNFROZEN）
│   └── app/main_sim_cli.c      # 编译后的 C11 固件协议模拟器 CLI（供 18 组共享向量跨实现一致性校验）
├── tests/
│   ├── test_fw_core.c          # 11 项 C11 主机单元测试与故障注入套件
│   ├── run_c11_protocol_vectors.py # 18 组共享协议测试向量直接注入 C11 编译产物验证
│   └── run_sw01_e2e_compat.py  # 跨窗口只读 E2E 回归（直接加载 SW-01 @ d53a5c2cc2 联调 FW-02 v1.1.0 模拟器）
├── docs/
│   ├── A0_HW_EVIDENCE_AND_RECOMMENDATIONS_FOR_AGENT0.md # 面向 00_MAIN 的 R2 真实网表审计证据与建议
│   ├── hw_dependencies.json    # 机读硬件依赖、R2 实证网表证据与显式 WAIT_* 列表
│   ├── INPUT_BASELINE_RECORD.md & baseline_manifest.json # R3 基线提交与 SHA-256 校验记录
│   └── ARCHITECTURE.md         # 架构、安全红线与冻结后迁移边界
└── evidence/                   # 实际本地构建报告、测试摘要与全量 SHA-256 清单
```

---

## 2. 本地一键验证入口

```bash
# 一键执行全部主机侧验证并生成 firmware/evidence/local_verification_report.json
python firmware/tools/build_and_test.py

# 单独运行跨窗口 SW-01 (v1.0.0) <-> FW-02 (v1.1.0) 实况 E2E 兼容测试
python firmware/tests/run_sw01_e2e_compat.py

# Linux / WSL2 下直接运行 Make 构建与 11 项 C11 单元测试
cd firmware && make clean all test
```

---

## 3. 安全红线与诚实验证边界

- **D04 硬件主保护不可替代**：过充/过放/过流/短路（`BQ29700/BQ29703`+`CSD85302L`）、闭环模拟限流、防倒灌与湿态 `<10ms` 切断（`TLV7031`+`TPS22919`）必须由硬件独立保障；固件绝不作为唯一安全保护机制。
- **诚实可观测性**：未接传感器或存在 I2C `0x55` 冲突的电池/温度通道必须显式标记 `unavailable` / `unknown` / `estimated` 并上报结构化故障码（`2011`–`2014`），**绝不伪装为实测值**。
- **诚实验证分层**：明确区分 Host C11 单元测试/模拟验证（`PASS`）、跨窗口 `SW-01` 兼容 E2E（`PASS`）与目标 MCU 交叉编译（`BLOCKED` — 无 ESP-IDF 工具链且硬件未冻结）、实板与 USB-C 物理传输测试（`BLOCKED` — 无 EVT 样板且 `usbc_physical_transport_verified = false`）。
