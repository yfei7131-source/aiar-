# IC01-R1-P-02｜ZYD-HALO-02-FW 交付索引

- **任务编号**：`IC01-R1-P-02`（负责人批准 `DEC-51～58`）
- **执行窗口 / 分支**：`02_FW` / `agent/fw-02`（父提交 `dbb936f96cd9033a850a0fa0bec64bd538376cb2`）
- **固定只读生产基线**：`0ca5e6a92f374685f47fc159b5b1de563b187904`（`firmware/src/`、`firmware/include/`、正式配置、镜像及 `FW02_SHA256_MANIFEST.json` Blob `3cc6da44...` 全程零修改）
- **唯一授权写入目录**：`firmware/docs/ic01_r1p/`
- **签认结论**：`CONDITIONAL`（`NOT FROZEN / NOT FOR FAB / ISOLATED CANDIDATE NOT DEPLOYED`）

## 核心交付件

| 文件 | 用途与证据类型 |
|---|---|
| `FIXED_INPUT_INDEX.json` | 6/6 固定输入 Git Blob SHA-1 实测比对记录、SHA-256 及本地工具链版本 |
| `PF1_NV_WRITE_PATH_AUDIT_AND_PATCH.md` | 全量 Flash/NVS 写入口审计、5 项 `0ca5e6a9` 反例、PF1 统一安全准入逻辑与次级 OTA 缺口登记 |
| `isolated_candidate/patches/gap_r1o_02_nv_safety_minimal.patch` | 可直接 `git apply` 到 `0ca5e6a9` 的最小统一补丁（仅 2 文件：`fw_app.h`、`fw_app.c`） |
| `isolated_candidate/include/halo/core/fw_app.h` & `src/core/fw_app.c` | 授权目录内隔离候选源码副本 |
| `isolated_candidate/tests/test_pf1_0ca5e6a9_counterexamples.c` | 在未修改 `0ca5e6a9` 上复现 5 项真实反例的独立 C11 测试 |
| `isolated_candidate/tests/test_pf2_nv_admission_regression.c` | PF2 9 组全场景安全准入与持久化回归测试（宿主逻辑替身） |
| `isolated_candidate/build_and_verify_r1p.sh` | 一键可复现构建、补丁核验、反例复现、PF2 回归与 ESP32-S3 Xtensa 目标核心编译脚本 |
| `logs/pf1_0ca5e6a9_counterexamples.log` | 原生 `gcc 13.3.0` 实跑日志（5/5 反例复现，`exit_code=0`） |
| `logs/pf2_patch_apply_check.log` | 原生 `git apply --check` 与字节一致性验证日志（`exit_code=0`） |
| `logs/pf2_host_regression.log` | PF2 9/9 PASS + 核心 19/19 PASS + 旧 R1E/R1H 单电芯 3150 mV 断言预期差异记录 |
| `logs/pf2_esp32s3_target_compile.log` | 原生 `xtensa-esp32s3-elf-gcc 16.2.0` 目标核心 ELF 编译、小端头检查与 `.text` 增量日志（`exit_code=0`） |
| `PF3_SINGLE_CELL_EMERGENCY_SLEEP_AND_SHUTDOWN_STUDY.md` | DEC-54 单电池应急休眠与安全关机方案研究（含 R1-O vs R1-N 双口径对比与防平均遮峰分析） |
| `PF3_POWER_AND_STATE_MATRIX.json` | 机器可读 PF3 功耗、瞬态峰值、恢复门禁与功能状态矩阵 |
| `GATE_MATRIX.json` & `SIGNOFF.json` | 逐项门禁矩阵与结构化签认（明确区分主机逻辑、目标核心编译、ESP-IDF 镜像 BLOCKED、实体 Flash/EVT NOT_RUN） |
| `MANIFEST.json` & `SHA256SUMS.txt` | 排除自引用的完整清单与 SHA-256 校验和 |

## 本地一键复现命令（WSL2 Ubuntu）

```bash
cd firmware/docs/ic01_r1p/isolated_candidate
bash ./build_and_verify_r1p.sh
```
