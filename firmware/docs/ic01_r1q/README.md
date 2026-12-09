# IC01-R1-Q-02｜ZYD-HALO-02-FW 交付索引

- **任务编号**：`IC01-R1-Q-02`（负责人已批准 `DEC-59～66`）
- **执行窗口 / 分支**：`02_FW` / `agent/fw-02`（父提交 `be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42`）
- **固定只读基线**：生产固件 `0ca5e6a92f374685f47fc159b5b1de563b187904`（`fw_app.c` Blob `692817cc...`、`FW02_SHA256_MANIFEST.json` Blob `3cc6da44...`）、R1-P 隔离工程 `be07d18d`、R1-P 新版电源 `13c8d364d962dbe37cff7a5887899bc1a93ff032` **全程零改动**
- **唯一授权写入目录**：`firmware/docs/ic01_r1q/`
- **签认结论**：`CONDITIONAL`（`NOT FROZEN / NOT FOR FAB / ISOLATED CANDIDATE NOT DEPLOYED`）

## 核心交付清单

| 文件 | 用途与证据层级 |
|---|---|
| `FIXED_INPUT_INDEX.json` | 10/10 固定输入 Git Blob SHA-1 `git rev-parse` 实测比对、SHA-256 及本地工具版本 |
| `QF1_SUPPLY_SWITCH_AND_ISOLATED_FIX.md` | `R1P-GPT-FW-01` 6 项反例复现、来源绑定计时与真实 USB 路径整改说明、历史失败保留记录 |
| `QF2_OTA_FLASH_BOUNDARY_STUDY.md` | `GAP-R1P-OTA-01` 全量 4 个 OTA Flash 写入口调用链只读审计、5 项实跑绕过反例与隔离建议 |
| `QF3_SINGLE_CELL_EMERGENCY_POWER_AND_SLEEP_STUDY.md` | 基于固定 R1-P（`13c8d364`）的 S1 深度休眠 / S3 安全关机研究（含 S2 对照与 215 mW 双电池风险） |
| `QF3_POWER_AND_STATE_MATRIX.json` | 机器可读 QF3 完整电源树账本、215 mW 双电池风险及 S1/S3/S2 矩阵 |
| `GATE_AND_DEFECT_MATRIX.json` & `SIGNOFF.json` | 逐项门禁与缺陷矩阵、分证据层级裁定（宿主逻辑 / 目标核心 ELF / ESP-IDF BLOCKED / EVT NOT_RUN） |
| `isolated_candidate/patches/r1q_fw_nv_safety_minimal.patch` | 相对 `0ca5e6a9` 的最小 2 文件完整隔离补丁（`fw_app.h`、`fw_app.c`） |
| `isolated_candidate/patches/r1p_to_r1q_incremental.patch` | 相对 R1-P `be07d18d` 的精确增量补丁 |
| `isolated_candidate/include/halo/core/fw_app.h` & `src/core/fw_app.c` | 授权目录内 R1-Q 隔离候选源码 |
| `isolated_candidate/tests/test_qf1_r1p_counterexamples.c` | 在重建 R1-P（`be07d18d`）上复现 6/6 `R1P-GPT-FW-01` 反例的独立测试 |
| `isolated_candidate/tests/test_qf1_r1q_regression.c` | R1-Q 6 组来源绑定 NV 安全回归与合法正控制测试 |
| `isolated_candidate/tests/test_qf2_ota_0ca5e6a9_counterexamples.c` | 在未修改 `0ca5e6a9` 上复现 5/5 `GAP-R1P-OTA-01` 绕过的只读测试 |
| `isolated_candidate/build_and_verify_r1q.sh` | 一键可复现构建、补丁核验、反例复现、回归及 ESP32-S3 Xtensa 核心编译脚本 |
| `logs/qf1_patch_and_parity_check.log` | R1-P 重建与 R1-Q 完整/增量补丁 `git apply --check` 及字节一致性日志 |
| `logs/qf1_r1p_counterexamples.log` | R1-P 6/6 反例实跑日志（`exit_code=0`） |
| `logs/qf1_r1q_host_regression.log` | QF1 6/6 PASS + 19/19 核心 PASS + 未修改 R1-P PF2 (`PF2-T04:319` 预期差异) + 保留 `R1F-T06:318` / `R1H-T04:333` 失败日志 |
| `logs/qf2_ota_0ca5e6a9_counterexamples.log` | 未修改 `0ca5e6a9` 5/5 OTA 绕过只读复现日志（`exit_code=0`） |
| `logs/qf3_esp32s3_target_compile.log` | 原生 `xtensa-esp32s3-elf-gcc 16.2.0` 小端 Xtensa LX7 目标核心 ELF 编译与三版本 `fw_app.o` 体积对比日志 |
| `MANIFEST.json` & `SHA256SUMS.txt` | 排除自引用的完整清单与内部 SHA-256 校验和 |

## 本地复现命令（WSL2 Ubuntu）

```bash
cd firmware/docs/ic01_r1q/isolated_candidate
bash ./build_and_verify_r1q.sh
```
