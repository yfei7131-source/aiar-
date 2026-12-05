# ZYD HALO FW-02 本地构建、ESP32-S3 目标构建与联合回归摘要（`IC01-R1-D-VERIFY-02`）

- **任务编号**：`IC01-R1-D-VERIFY-02`（窗口：`02-嵌入式固件-FW`）
- **中央基线**：`main @ 5598c9f9df619263907b5635363e2d331b556205`
- **MASTER 固定输入**：`agent/master-r5-r6-r3 @ 3d4ce32749dae698642bde1d545bfbd4ad7fc2ce`（`HARDWARE_INTERFACE v1.4.0-ic01-r1d`）
- **工作分支**：`agent/fw-02`（基线：`f6c03fb2c6eddce65eba578de4e1580f0f588762`，PR `#12` 保持 `OPEN`）
- **目标工具链**：`xtensa-esp-elf-gcc (crosstool-NG esp-16.2.0_20261109) 16.2.0` + `GNU size 2.47.20260726`
- **目标构建配置**：`firmware/sdkconfig.defaults.esp32s3fh4r2_r1d`（严格锁定 `ESP32-S3FH4R2` Quad Flash/PSRAM）
- **统一验证入口**：`python firmware/tools/build_and_test.py`

## 四类证据分层结论

| 证据类别 | 状态 | 实证结果 |
|---|---|---|
| **`STATIC_ANALYSIS`** | **`PASS`** | GCC 13.3.0 & `xtensa-esp32s3-elf-gcc 16.2.0` 零告警严格编译（`-std=c11 -Wall -Wextra -Werror -Wpedantic`）；`U1` 合同与 `PCB1.net` 0 漂移；编译期与运行期锁定 `ESP32-S3FH4R2` Quad-PSRAM（禁止 Octal `R8`）；完成 4 阶段端到端最坏延迟与 `3.0 / 3.5 ms`、`100 / 120 mW` 核查 |
| **`HOST_TEST`** | **`PASS`** | C11 单元测试与故障注入 **19/19 PASS**（完整保留 16 项历史用例 + 新增 3 项 R1-D 用例：SKU 锁与 `100 mW` 统一、`HW_SHED_N` 硬件优先与 500 ms 安全恢复防绕过、去桩后的双 `BQ27427` 串联与 `TCA6408A` 真实驱动）；47/47 错误码一致；18/18 C11 & Python 协议向量；`SW-01`/`SW-02` 跨窗口 E2E 零破坏兼容（`03_SW` 保持暂停） |
| **`TARGET_BUILD`** | **核心 ELF `PASS` / 完整 ESP-IDF 可烧录镜像 `BLOCKED`** | 真实 `xtensa-esp32s3-elf-gcc 16.2.0` 编译全部 12 模块（退出码 `0`）：`libzyd_halo_fw_core_esp32s3.a` (`text=43,001 B / data=0 / bss=38,912 B`)、`zyd_halo_fw_esp32s3_core.elf` (`text=4,587 B / data=16 B / bss=760 B`)，已保存编译日志与链接映射（`firmware/evidence/esp32s3_target/`）；因本地未安装完整 ESP-IDF v5.x SDK/bootloader/`esptool`，完整可烧录固件镜像与烧录参数明确标记 `BLOCKED` |
| **`PHYSICAL_BLOCKED`** | **`BLOCKED`** | 无实体 EVT 板卡；物理 3 ms 无线停发与电源轨稳定耗时、真实电芯 SOA/ESR、USB-C 物理传输均未实测，绝不以 PWL/软件返回时间替代 |
