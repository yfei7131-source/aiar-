# ZYD HALO A0 固件核心（`firmware/`）

- **负责人**：Agent 2（FW-01 嵌入式固件负责人）
- **独立分支**：`agent/fw-01`（候选 PR，不直接合并 `main`）
- **通信协议唯一来源**：`interfaces/device_protocol/DEVICE_PROTOCOL.json`（v1.0.0）
- **硬件状态声明**：**NOT FROZEN / 无实体开发板**。所有未冻结主控（`ESP32-S3FH4R2` vs `ESP32-S3-PICO-1-N8R8`）、GPIO 引脚、I2C 地址与器件均采用可配置 BSP + Mock HAL 实现，**不宣称真实硬件驱动已通过实板验证**。

---

## 1. 模块架构

```text
firmware/
├── Makefile                    # 严格 C11 (-Wall -Wextra -Werror -Wpedantic) 本地构建入口
├── CMakeLists.txt              # CMake 构建入口（兼容 Host / 未来 ESP-IDF 组件接入）
├── tools/build_and_test.py     # 一键构建、C11 单元测试、故障注入、双端协议向量一致性验证
├── include/halo/
│   ├── hal/                    # 与硬件解耦的 HAL vtable（时间/GPIO/I2C/ADC/四电池硬件感知/音频/相机/无线/USB-C维护）
│   ├── bsp/                    # 可配置板级配置（未冻结引脚统一 HALO_PIN_UNASSIGNED = -1）
│   ├── core/                   # 状态机、四电池管理、6温区功耗温控、优先级事件队列、协作调度器、C11协议引擎、SHA256/HMAC
│   └── drivers/mock/           # Host Mock HAL 与故障注入接口
├── src/
│   ├── bsp/bsp_profiles.c      # Mock / S3FH4R2+PACK142 / S3PICO+PACK149 可替换配置表
│   ├── core/                   # 零动态堆分配(malloc-free) 嵌入式 C11 核心实现
│   ├── drivers/mock/           # 确定性主机仿真与故障注入驱动
│   ├── drivers/esp32s3_stub/   # 受保护的 ESP-IDF 适配骨架（引脚未冻结时拒绝绑定，返回 HALO_ERR_HW_UNFROZEN）
│   └── app/main_sim_cli.c      # 编译后的 C11 固件协议模拟器 CLI（供共享向量跨实现一致性校验）
├── tests/
│   ├── test_fw_core.c          # 主机单元测试 + 故障注入测试套件
│   └── run_c11_protocol_vectors.py # 将共享协议测试向量直接注入 C11 编译产物验证
├── docs/
│   ├── INPUT_BASELINE_RECORD.md & baseline_manifest.json       # 输入基线版本与 SHA-256 哈希
│   ├── HW_INTERFACE_AND_UNRESOLVED_PINS_FOR_AGENT0.md & .json  # 提交 Agent 0 的硬件依赖与未决引脚清单
│   └── ARCHITECTURE.md                                         # 架构、状态机、电源安全红线与迁移边界
└── evidence/                   # 实际本地构建与自动化测试运行记录
```

---

## 2. 本地构建与全量自动化测试

```bash
# 推荐：一键自动检测本地 GCC/Make（Linux/macOS/Windows WSL2），完成构建 + 单元测试 + 故障注入 + 双端协议一致性验证
python firmware/tools/build_and_test.py

# 或在 Linux / WSL2 下直接使用 Make：
cd firmware && make clean all test
```

## 3. 安全红线（D04）

- **电池硬件保护绝不依赖软件作为唯一保护机制**：过充/过放/过流/短路保护（`BQ29700/BQ29703`+`CSD85302L`）、闭环模拟限流、防倒灌理想二极管与湿态 `<10ms` 切断（`TLV7031`+`TPS22919`）必须由硬件独立闭环。
- 固件层负责 3.20 V 软件低电截止（满足 WP1 TB5 保证 ESP32-S3 ≥ 3.095 V）、热插拔降载、6 温区温控、故障锁存与状态上报，且绝不允许协议指令绕过硬件安全故障或硬件隐私 LED 互锁。
