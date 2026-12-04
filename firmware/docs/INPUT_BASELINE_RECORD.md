# ZYD HALO FW-02 输入基线与约束记录（`INT-02-CR01-R5-R6-R3`）

- **维护责任人**：`02_FW`（FW-02 固件与硬件适配，统一通信协议唯一维护者）
- **基线仓库**：`https://github.com/yfei7131-source/aiar-`
- **管理基线锚点**：`main` @ `f5246ac7ec02c99c6141a1f518358347410feaa0`
- **R2 工程归档锚点**：`366076e02ee057fcca0ee8e22cde7943366c8b95`（`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`，`3,358,738 bytes`，SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`，Git blob SHA-1 `d8e07c4655830d0aef3f477938817856fdefed68`）
- **工作分支**：`agent/fw-02`（自 `f5246ac7` 干净分出，仅选择性继承 `agent/fw-01 @ d1ba1449fa435f36ee101dd908352f36471622d5` 的 `firmware/` 与 `interfaces/device_protocol/`，不触碰 `main` 或其他专项分支）
- **硬件冻结状态**：**`NOT FROZEN / NOT FOR FAB`**

---

## 1. 固定输入提交锚点（只读引用，已逐项核验）

| 角色 / 分支 | 固定输入 Commit | 角色用途 |
|---|---|---|
| `main`（管理基线） | `f5246ac7ec02c99c6141a1f518358347410feaa0` | R3 `agent/fw-02` 分支基线与 `STATE.md` / `ARCHIVE_INDEX.json` 来源 |
| `R2 归档锚点` | `366076e02ee057fcca0ee8e22cde7943366c8b95` | R2 原始 `PCB1/PCB2/PCB3_r6r2.kicad_pcb` 与网表实证审计来源 |
| `FW-01` (`agent/fw-01`, PR #1) | `d1ba1449fa435f36ee101dd908352f36471622d5` | 继承的 C11 固件核心与 `DEVICE_PROTOCOL.json v1.0.0` 基线 |
| `SW-01` (`agent/sw-01`, PR #5) | `d53a5c2cc24e29cb75b2716b903b74355d57b23a` | 跨窗口 `03_SW` 兼容 E2E 回归验证客户端（只读引用） |
| `QA-01` (`agent/qa-01`, PR #3) | `8b83bda3b247a9485adf967d321ba7979502cf3d` | 验证框架参考（等待 `engineering/qa/VALIDATION_API.md`） |
| `ME-01` (`agent/me-01`, PR #4) | `81c947e339586f6953c557fc6339ed7da70efa46` | 结构与包络参考（等待 `mechanical/MECHANICAL_INTERFACE.json`） |
| `SCM-01` (`agent/scm-01`, PR #2) | `0bb61a0365580cce815f883fd13f7c383b189379` | 物料候选参考（等待 `sourcing/SOURCING_CANDIDATES.csv`） |
| `EDA-01` (`agent/eda-01`, PR #6) | `085ed46300eb4f197fb0f26c7879607150d8f3a3` | PCB/原理图接口参考 |
| `EDA-02` (`agent/eda-02`, PR #7) | `984155eaf8b183c51fb12f6fd04b9b3caec924f0` | R3 电气设计协同参考 |

---

## 2. 关键基线文件 SHA-256 核验

机读清单同步保存于 `firmware/docs/baseline_manifest.json`。

| 仓库路径 | 字节数 | SHA-256 |
|---|---:|---|
| `STATE.md` | 17,057 | `f04411fdaed8f6c13c9ad019fbdf52c1b237547102ea8523711b6f9d0a218a43` |
| `research/INT-02/CR01-R5-R6-R2/ARCHIVE_INDEX.json` | 850 | `cb460c86a90760781f84161c79125c96e17336080fe16909cde9aeb27d153efd` |
| `research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip` | 3,358,738 | `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` |

---

## 3. 显式跨窗口等待清单（`WAIT_*`）

截至本轮提交时，`origin/main`（`f5246ac7`）尚未落地以下由其他窗口独占维护的共享契约，故本仓显式保留等待标记，不擅自越界创建或篡改：

| 标记 | 所属窗口 | 目标文件 | 对 `02_FW` 影响 |
|---|---|---|---|
| `WAIT_contracts_BASELINE_LOCK` | `00_MAIN` | `contracts/BASELINE_LOCK.json` | 正式冻结轮次基线锁 |
| `WAIT_contracts_HARDWARE_INTERFACE` | `00_MAIN` | `contracts/HARDWARE_INTERFACE.json` | 决定主控型号、实板引脚表、双 `BQ27427` 总线方案（推荐 `I2C0/I2C1`）、`BMI270` 电平 ECO、`TUSB320L` 走线 ECO、四电池与皮肤 NTC 可观测通道；未发布前 `pins_frozen` 保持 `false` |
| `WAIT_engineering_qa_VALIDATION_API` | `01_QA` | `engineering/qa/VALIDATION_API.md` | 统一 QA 自动化接入接口 |
| `WAIT_mechanical_MECHANICAL_INTERFACE` | `04_ME` | `mechanical/MECHANICAL_INTERFACE.json` | 皮肤 NTC 贴附与物理按键位置确认 |
| `WAIT_sourcing_SOURCING_CANDIDATES` | `05_SCM` | `sourcing/SOURCING_CANDIDATES.csv` | 候选 MCU / 传感器 / 电池料号供应链确认 |
| `WAIT_engineering_eda_R3_NETLIST` | `06_EDA` | `engineering/eda/` | 基于冻结接口完成 R3 ECO 后的最终网表 |
