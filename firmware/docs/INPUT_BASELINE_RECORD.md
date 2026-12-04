# ZYD HALO FW-02 输入基线与约束记录（`INT-02-CR01-R5-R6-R3-IC01`）

- **维护责任人**：`02_FW`（FW-02 固件与硬件适配，统一通信协议唯一维护者）
- **基线仓库**：`https://github.com/yfei7131-source/aiar-`
- **IC01 中央管理基线锚点**：`main` @ `81b03afa7c0262f8b7ad2db6edc483978b0614c8`
- **分支分叉基线锚点**：`main` @ `f5246ac7ec02c99c6141a1f518358347410feaa0`（前序 `agent/fw-02` 提交：`9220772352e0f7f7c3b9caadd58e714fa74ac4a1`，候选 PR #12；禁止重置/强推，增量续提交）
- **R2 工程归档锚点**：`366076e02ee057fcca0ee8e22cde7943366c8b95`（`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`，`3,358,738 bytes`，SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`，Git blob SHA-1 `d8e07c4655830d0aef3f477938817856fdefed68`）
- **工作分支**：`agent/fw-02`（独占写入目录：`firmware/`、`interfaces/device_protocol/`；严禁越权修改其他目录或 `main`）
- **硬件冻结状态**：**`NOT FROZEN / NOT FOR FAB`**
- **IC01 阶段状态**：`IC01-1` **`PASS`**，`IC01-3` **`WAIT_INPUT`**（等待 `00_MASTER` 发布正式 `SNAP-1`）

---

## 1. IC01 固定输入与七窗口版本索引（只读引用，已逐项核验）

依据 `AGENT_INDEX.json` (`81b03afa7c0262f8b7ad2db6edc483978b0614c8`) 与中央验收报告 `CENTRAL_REVIEW.md`：

| 窗口 / 角色 | 分支 / PR | 固定输入 Commit | 状态 / 对 `02_FW` 作用 |
|---|---|---|---|
| **中央管理基线** | `main` | `81b03afa7c0262f8b7ad2db6edc483978b0614c8` | `STATE.md`、`CENTRAL_REVIEW.md`、`AGENT_INDEX.json`、`IC01_TASK_PLAN.md` 权威基线 |
| **`00_MASTER`** | `agent/master-r5-r6-r3` (PR #14) | `79af0b682544151acf443e313ee51a359d41c285` | `ECO_STAGED_NOT_SNAP1`；本轮 `02_FW` 已逐焊盘审计其 `eco_staging_candidate` 并交付 `IC01_FW02_HANDOFF_TO_00_MASTER.md` 与 `IC01_FW02_TO_00_HARDWARE_MAPPING.json` |
| **`01_QA`** | `agent/qa-02` (PR #11) | `90aae2d8107ea057f9b8ed7c6ff5eb1cde1b7add` | `HALO EDA Executor v3` 准入与 PCB2 真值签认参考 |
| **`02_FW`（本窗口）** | `agent/fw-02` (PR #12) | `9220772352e0f7f7c3b9caadd58e714fa74ac4a1`（前序 HEAD） | 继承前序 R3 成果，本轮增量提交 IC01-1 成果 |
| **`03_SW`** | `agent/sw-02` (PR #10) | `25aa20bb151f396937a6b3b458f42ab0142330c1` | `CONDITIONAL`；本轮已完成 `v1.1.0` 增量同步指引（`FW02_TO_SW02_SYNC_GUIDE.json`）及实况 E2E 联调（Suite A `v1.0.0` + Suite B `v1.1.0` 全 PASS） |
| **`04_ME`** | `agent/me-02` (PR #9) | `6b171f40ac95c26588f3ae3817e2c8edb859106a` | 器件包络/限高区/机械公差约束参考 |
| **`05_SCM`** | `agent/scm-02` (PR #8) | `b3b7db673194c0f3acb5855d1b7849763aeb7f9c` | 供应链与新增器件料号核查参考 |
| **`06_EDA`** | `agent/eda-03` (PR #13) | `b7574026d975a7edf1d95a07ec4011dcab1c63a5` | R3 EDA 协同参考 |
| **历史继承/回归锚点** | `agent/fw-01` (PR #1) / `agent/sw-01` (PR #5) | `d1ba1449fa435f36ee101dd908352f36471622d5` / `d53a5c2cc24e29cb75b2716b903b74355d57b23a` | 持续保留 `SW-01 v1.0.0` 向后兼容回归 |

---

## 2. 关键基线与跨窗口只读输入 SHA-256 核验

机读清单同步保存于 `firmware/docs/baseline_manifest.json`。

| 来源 Commit | 仓库路径 | 字节数 | SHA-256 |
|---|---|---:|---|
| `81b03afa` (`main`) | `STATE.md` | 18,320 | `5a462f1775a673397cab4e6bfbaf82ffa48155d14de0aa6b31cac1f4bb4ce2de` |
| `81b03afa` (`main`) | `research/INT-02/CR01-R5-R6-R3/CENTRAL_REVIEW.md` | 2,766 | `377ea9a287d281b95caead472d3b368b3ba5003731fe7a77dce99937cc124eb2` |
| `81b03afa` (`main`) | `research/INT-02/CR01-R5-R6-R3/AGENT_INDEX.json` | 2,613 | `8d19df6fa6785e95cbb50b8306aeba313b92b17798ba6ac1964090112eac027e` |
| `81b03afa` (`main`) | `research/INT-02/CR01-R5-R6-R3/IC01_TASK_PLAN.md` | 4,486 | `127cbb58f06df5c3679c842771e6e1d023d3a7e7f79ae57ae7596a1edbddd32f` |
| `79af0b68` (`00_MASTER`) | `contracts/BASELINE_LOCK.json` | 8,208 | `803768cfd816440c9a6b77e04ff535da653bbdc208fa7c9382cf3ad3481764bb` |
| `79af0b68` (`00_MASTER`) | `contracts/HARDWARE_INTERFACE.json` | 57,053 | `7443ac48a6e2b6d728ff2d92823c756abbb6f94b9c623168732c2d821a2f6988` |
| `79af0b68` (`00_MASTER`) | `engineering/master_r5_r6_r3/WAIT_INPUTS_AND_HANDOFF.md` | 7,219 | `a475b39d7c5b1d869fa7916b9fa3311a7791066d0eb5a664be126ac27077ed35` |
| `25aa20bb` (`03_SW`) | `software/app/PROTOCOL_DEPENDENCY.json` | 1,529 | `9838595985ad2aeb133364062b49a365999d34852307d38684f96893ac425039` |
| `25aa20bb` (`03_SW`) | `software/app/runtime/protocol_fw01.py` | 52,954 | `bee627b8ab1245a80cd0290e13b1ff4e9fc1505f3dd75ef0721e5985f11d5699` |
| `25aa20bb` (`03_SW`) | `software/app/runtime/protocol_port.py` | 15,733 | `e804eea0bc97400cc4b9f2b491fea2ff3945acaa4c14ecef9b598e832caf1eca` |
| `366076e0` (`R2 归档`) | `research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip` | 3,358,738 | `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` |

---

## 3. 显式跨窗口等待清单（`WAIT_*`）与 IC01-3 阻塞条件

| 标记 | 所属窗口 | 目标文件 / 条件 | 对 `02_FW` 影响与恢复条件 |
|---|---|---|---|
| **`WAIT_SNAP1_BASELINE_LOCK_AND_HARDWARE_INTERFACE`** | `00_MASTER` | `contracts/BASELINE_LOCK.json` (`SNAP_1=PUBLISHED`) 与 `contracts/HARDWARE_INTERFACE.json` (`SNAP-1`, `pins_frozen=true`) | **直接阻塞 `IC01-3` 固件增量回归**：`00_MASTER @ 79af0b6` 当前仍为 `ECO_STAGED_NOT_SNAP1`，且存在 5 项 PCB 网表缺陷（`F1..F5`）。须待 `00_MASTER` 修复 `F1..F5`、合入 `QA/ME/SCM/FW` 签认并发布 `SNAP-1` 后，`02_FW` 立即基于 `SNAP-1` 更新 BSP 绑定并完成 `IC01-3` 回归 |
| `WAIT_FW02_OPEN_SIGNAL_PINS_CONFIRM` | `00_MASTER` | `SNAP-1` 中 `BTN_MAIN`、`PRIVACY_LED_SENSE`、`IMU_INT1`、`OPT_DET`、`VSYS_OPT_EN`、`VBUS_DET`、`SKIN_NTC_L/R` 最终物理引脚分配 | 确定前在未冻结候选 BSP 中显式保持 `OPEN` / 不可观测掩码 |
| `WAIT_ESP_IDF_TOOLCHAIN_AND_EVT_BOARD` | 本地工具链 / EVT | `idf.py` / `xtensa-esp32s3-elf-gcc` 与冻结后的 EVT 实体样板 | 决定目标 MCU 交叉编译与实机/USB-C 物理传输验证（当前诚实保持 `BLOCKED`，`usbc_physical_transport_verified=false`） |
