# ZYD HALO｜IC01-R1-W-02（02 FW）快速降载端到端时延、可行性与真实台架方案研究

> **治理状态**：`RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB / CONDITIONAL`  
> **角色与授权**：`02_FW`（分支 `agent/fw-02`，父版本 `de0dd2d0fa33ff22b1c80297f814ed23319b2f00`，唯一授权写入目录 `firmware/docs/ic01_r1w/`），依据负责人授权 `DEC-114`、`DEC-117`。  
> **严格红线**：全程 **零修改** 固定生产固件（`0ca5e6a9`）、配置、镜像及历史 `ic01_r1q` 目录；不写生产或隔离候选生产实现；不冻结 `2 ms`、`35 ms` 及 `D08-B`；不部署、不烧录、不采购台架、不实施带电实测；PR #12 保持 `OPEN`。

---

## 1. 核心交付物索引

| 文件 | 对应任务 | 核心内容与裁定 |
|---|---|---|
| `W0_SHED_LATENCY_CONTRACT.json` | **W0** | 端到端时延合同（`t_ev`, `t0`, `t_hw_plane_a`, `t1`, `t2`, `t3`, `t4_start/end`, `t5`, `t_vmin`）、负载面 `A/B/C` 严格定义、安全优先级/Flash-OTA 准入/异常恢复守恒规则，以及四级证据（理论 WCET / 主机模型 / 目标核心编译 / 实体硅片）不可互换契约（`PASS_SCOPED`）。 |
| `W1_SHED_FEASIBILITY_MATRIX.json` | **W1** | `0.5 / 1.0 / 2.0 / 3.5 / 4.0 ms` 候选与固定 `00 R1-V`（`e118f40b`）`V0/V1` 需求对照矩阵、6 种并发最坏工况（`C0..C5`）理论边界、`1.60×` 阶跃 RF 负载 vs 线性斜坡储能惩罚证明，以及对未修改 `0ca5e6a9` 的只读静态与主机代码审计发现（`W1-CODE-01..05`）（`CONDITIONAL`）。 |
| `W2_TARGET_BENCH_TEST_PLAN.md` | **W2** | 真实 EVT `ESP32-S3FH4R2` 硬件台架测试方案（5 类电子/弹跳触发 + 随机相位、示波器/电流/RF 统一时间基准、6 类负载角、`N >= 1000` 严苛最大值与零异常判据、去偏斜校准、原始波形与 CSV 归档格式、安全急停红线及 6 项设备/授权缺口）（`PASS_SCOPED`；实体测试 `NOT_RUN`）。 |
| `FIXED_INPUT_INDEX.json` | 预检 | 全部 22 项固定只读输入（含 17 项核心合同/R1-V/R1-Q/生产核心 Blob 与 5 项生产源码参考）精确 Git Blob SHA-1、原始字节 SHA-256 及本地 CPU/磁盘/工具链预检记录。 |
| `GATE_AND_DEFECT_MATRIX.json` | 门禁 | 继承全部 38 项正式门禁（`6/29/1/1/1`、`M09 FAIL`、`T02 OPEN`、`SNAP-1 BLOCKED`），并独立登记 `W1-CODE-01..04` 与 `W1-WAVEFORM-STEP-01`。 |
| `SIGNOFF.json` | 签认 | 四级证据分列、逐项裁定与剩余阻塞项（总裁定：`CONDITIONAL`）。 |
| `research_tools/` & `logs/` | 实证 | 只读 C11 主机快降审计 `test_w1_fast_shed_path_audit.c`（`6/6 PASS`，复现 `W1-CODE-03`）、只读 `xtensa-esp32s3-elf-gcc 16.2.0` 指令数静态审计（`~311` 条核心指令、`0` 堆分配、`0` FPU）、Python 解析与 `V0/V1` 字节交叉核验脚本及全部原始命令行日志（`exit_code=0`）。 |

---

## 2. 关键工程发现摘要（均保持未冻结）

1. **五档候选窗口与 `00 R1-V V0` 的核心张力**：
   - **`0.5 ms` 与 `1.0 ms (S2)`**：在活跃 Wi-Fi 4 / BLE 2M 发射下 **纯软件不可行**（仅硬件 Plane A `<6 µs` 或无无线空闲态 `C0 <= 0.415 ms` 可达；且 `V0 S2` 亦出现坡后短暂重触限流）。
   - **`3.5 ms` 与 `4.0 ms (S0)`**：在限制短 TXOP 与 `QF1/QF2` 禁写 Flash 后 **软件可达**（`C1/C2 <= 2.08 ms`），但 **`00 R1-V V0` 已证实 `S0 4.0 ms` 在 `WC60C_ESR130` 下跌穿 `3.000 V` 硬底线**（Route B `140..170 mW` = `2.9228..2.9563 V` FAIL；Route A `190 mW` = `2.9969 V` FAIL）。
   - **`2.0 ms (S1)`**：`V0` 线性斜坡模型下满足 `>= 3.0504 V`，但实板为 **`CONDITIONAL / UNPROVEN / NOT_FROZEN`**——原因包括 `0ca5e6a9` 中 4 项代码实审缺口（`W1-CODE-01..04`）、ESP-IDF 闭源 Wi-Fi PHY 中止实测未知，以及 **真实 Wi-Fi PA 阶跃平台负载（`2.0 ms`）较 `V0 S1` 线性斜坡（等效 `1.25 ms`）多消耗 `1.60×` 母线电容电荷**（Route B `170 mW WC60C` 距 `3.05 V` 仅余 `+0.37 mV` 裕量！）。
2. **未修改生产固件 `0ca5e6a9` 的 4 项实审缺口（仅登记，不改动源码）**：
   - `W1-CODE-01`：`esp32s3_hal_adapter.c:62-68,152-167` 在 `ESP_PLATFORM` 下缺 `xTaskNotifyFromISR()+portYIELD_FROM_ISR()` 及显式 `gpio_install_isr_service(LEVEL3|IRAM)`。
   - `W1-CODE-02`：`esp32s3_hal_adapter.c:420-423` 采用阻塞式 `esp_wifi_stop()`（`2..20+ ms`）且无 TXOP/A-MPDU 空中时长上限。
   - `W1-CODE-03`：**主机实跑复现（`W1-AUDIT-02`）** `power_mgr.c:54-62` 先调用 `set_opt_rail_enable(false)`（`I2C0 TCA6408A`），后调用 `wifi_stop_media_ap()`，与驱动层正确顺序相反，存在 I2C 阻塞拖慢 RF 关断风险。
   - `W1-CODE-04`：`sdkconfig` 未启用 `CONFIG_SPI_FLASH_AUTO_SUSPEND` 且生产尚未合入 `QF1/QF2` 写入准入，并发 Flash 擦写关闭 SPI0 缓存 `0.4..50+ ms`（4 KB 擦除手册上限 `200..400 ms`），会直接击穿所有快降候选窗口。
3. **Pogo 金属弹跳与 FW 边界（来自 `00 R1-V V1`）**：
   - 4 周期金属 Pogo 弹跳反灌峰值在 `308..431 µs` 内达到 `-62.90 mA`（C2）/ `-38.53 mA`（C3），属于亚毫秒硬件物理域；任何固件 ISR 均无法抑制 `TB6 < 10 mA` 反向电流，抑制责任完全归属 `00_MASTER` 硬件，固件负责弹跳边沿合并与 `500 ms RECOVERY_HOLD` 防误释放（已由 `W1-AUDIT-04` 验证逻辑）。

---

## 3. 复现命令（只读，不改动任何生产文件）

```bash
# 在 WSL2 / Linux 环境下执行（所有临时产物均写于 /tmp/zyd_halo_r1w_readonly）
bash firmware/docs/ic01_r1w/research_tools/run_r1w_readonly_audit.sh
```

- 主机 C11 审计日志：`firmware/docs/ic01_r1w/logs/w1_host_shed_audit.log`（`6/6 PASS`, `exit_code=0`）
- Xtensa LX7 只读静态审计日志：`firmware/docs/ic01_r1w/logs/w1_readonly_target_static_audit.log`（`exit_code=0`；`idf.py=ABSENT`）
- `00 R1-V V0/V1` 交叉核验与并发模型日志：`firmware/docs/ic01_r1w/logs/w1_latency_model_calc.log`（`exit_code=0`）
- 预检与固定输入校验日志：`firmware/docs/ic01_r1w/logs/preflight_and_pinned_inputs.log`（`22/22 VERIFIED`, `exit_code=0`）
