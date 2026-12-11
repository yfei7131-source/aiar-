# ZYD HALO｜IC01-R1-Y-02（02 FW）低电量四电池故障前 155 mW 功耗管理与功能可行性研究

> **治理状态**：`RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB / CONDITIONAL`  
> **角色与授权**：`02_FW`（分支 `agent/fw-02`，父版本 `6bc91a2ed1dcd1a616feef259c6fa7ef05f1c188`，唯一授权写入目录 `firmware/docs/ic01_r1y/`），依据负责人批准 `DEC-130`、`DEC-132`。  
> **严格红线**：全程 **零修改** 固定生产固件 `0ca5e6a9` 与历史目录 `ic01_r1w`；不消费 `00 MASTER` 动态 HEAD（仅锚定固定 `R1-X f0ac7309`）；不冻结 `155 mW`、`2 ms`、`4 ms`、`35 ms`、`D08-B` 及任何调度/滞回阈值；不烧录、不部署、不采购、不实施带电实测（实体测试标记 `NOT_RUN`）；不重复 R1-W 六组历史时延研究；PR #12 保持 `OPEN`。

---

## 1. 核心交付物索引

| 文件 | 对应任务 | 核心内容与裁定 |
|---|---|---|
| `Y0_PREFAULT_POWER_REQUIREMENTS.json` | **Y0** | 精确拆解 `00 R1-X X1`（`x1_c12/c13`）`155 mW` 负载域（仅 `B_l3` 直接 `3V3`，不含 `U5 1V8 LDO` `64.17 mW` 与 `VSYS` Plane A `117 mW`，非整机功率）、`4 ms` 瞬态时窗物理约束、各子系统 `3V3` 功耗需求、`0ca5e6a9` 四类能力分级及 `OBS-01..04` SOC/拓扑观测误差（`PASS_SCOPED`）。 |
| `Y1_FUNCTION_AND_CONTROL_FEASIBILITY.json` | **Y1** | 严格分列 **可实现 / 不可实现 / 未知** 三类结论、完整 `G01..G12` 与 `R-OTA/R-PRIV` 功能影响与降级成本矩阵、实跑复现 5 项生产代码反例（`Y1-CE-01..05`）与 1 项均值假象反例（`Y1-CE-06`），完整继承 `W1-CODE-01..04` 与 `W1-WAVEFORM-STEP-01`（`CONDITIONAL`）。 |
| `Y2_FW_HW_CONTRACT_AND_TEST_PLAN.md` | **Y2** | 软硬件功率域与保护交换合同、需中央固定的 6 项接口差异（`IF-DELTA-Y-01..06`），以及增量式未来实体前置功耗/突发/观测验证方案（`YL-01..07`，`PHYSICAL_TEST = NOT_RUN`）（`PASS_SCOPED`）。 |
| `FIXED_INPUT_INDEX.json`、`GATE_AND_DEFECT_MATRIX.json`、`SIGNOFF.json`、`MANIFEST.json`、`SHA256SUMS.txt` | 治理与清单 | 24/24 固定输入 Blob 与 SHA-256 实核（锚定 `95d4b341` 合同、`15effdf8` `DEC-133..138` 治理状态、`f0ac7309` 00 R1-X、`6bc91a2e` 02 R1-W 及 `0ca5e6a9` 生产源码）；完整保留 38 门禁与 WBS 36/100 基线。 |
| `research_tools/` & `logs/` | 只读实证 | C11 只读反例测试 `test_y1_prefault_power_audit.c`（**5/5 复现**, `exit_code=0`）+ Python 功率域/突发/ESR/静态代码核验脚本 `y1_prefault_power_model_calc.py`（**6/6 静态核查确认**, `exit_code=0`）及完整原始日志。 |

---

## 2. 真实技术结论摘要（未冻结）

1. **`155 mW` 精确域与时窗真相**：`x1_c12` 的 `155 mW` 仅指直接 `3V3` 负载 `B_l3`（`46.97 mA @ 3.30 V`，扣除外设 `6.8..13.8 mW` 后留给 `ESP32-S3` 仅 `141.2..148.2 mW`），而非整机功率（Route B 下 `U4` Buck 总输出 `219.17 mW`、有效整机 `307 mW`、电池端输入 `~365..385 mW`）；且其约束对象是 **`4.0 ms` 瞬态窗口**而非 `1 s` 平均值。
2. **三类清晰裁定**：
   - **可实现（仅限严重降级的低电量待机模式）**：未来获准整改后，可由开环前置模式准入实现低电量待机/安全监测/按键/`BMI270` 手势唤醒（`CPU <= 40..80 MHz` 或 Light-Sleep，RF/相机/Flash/OTA 全部禁用）。
   - **不可实现（物理违背 `155 mW / 4 ms` 或硬件边界）**：活跃 Wi-Fi 4 TX/RX（`264..1155 mW`）、连续/多毫秒 BLE（`307..667 mW`）、相机拍照与 PSRAM 编码（`> 435 mW`）、SPI Flash/NVS/OTA 擦写（`234..380 mW` + SPI0 缓存关闭）、持续 `160/240 MHz` CPU、闭环 `3V3` 瓦特计控制（PCB 无 `3V3` 电流传感器，轮询 `100 ms` / 电量计 `1 s`）、ESP32 片内 RF 独立硬件断电，以及把软件平均功率当硬件安全保护（`Y1-CE-06` 定量证伪）。
   - **未知（须 EVT 实测或专项脉冲仿真）**：`<= 0.4 ms` 单包 BLE 稀疏保活脉冲、`ESP32-S3FH4R2` 片内 2 MB Quad PSRAM 板级电流、鼻梁 `1V8` 相机 `CAM_PWDN` 真实待机漏流（`X1` 建模 `35 mW` = Route B 在 `3V3` 上吃掉 `64.17 mW`！）、`PACK-142/149` 低温/老化 DCIR 及实板 Wi-Fi 停止耗时。
3. **未修改 `0ca5e6a9` 实跑复现的 5 项新反例**：
   - `Y1-CE-01`：新鲜可拆电芯（`3.90 V`）掩盖 `3.20 V` 低电量基础小电芯 -> 仍放行 `480 mW` Wi-Fi。
   - `Y1-CE-02`：无 `155 mW` 模式，低电量 4 节限额为 `400 mW`，最低模式 `M0_A0_IDLE = 220 mW`。
   - `Y1-CE-03`：充后拔线 `STALE` SOC（62 s 未校验）未 fail-closed，仍放行 Wi-Fi。
   - `Y1-CE-04`：`100 ms` 周期轮询滞后 `4 ms` 窗 `25×`（`+50 ms` 仍完全未感知 `3.18 V` 跌落）。
   - `Y1-CE-05`：中段低电量跌至 `3.20 V` 后，`halo_dfu_write_chunk()` 与 `write_nv_slot()` 均继续写入 Flash。

---

## 3. 复现命令（100% 只读）

```bash
bash firmware/docs/ic01_r1y/research_tools/run_r1y_readonly_audit.sh
```
