# ZYD HALO｜06_EDA (`EDA-03`) 执行交付、跨窗口交接契约与待输入清单

- **执行窗口**：`06_EDA`
- **候选分支**：`agent/eda-03`（独立 worktree，基于管理锚点 `f5246ac7ec02c99c6141a1f518358347410feaa0` 检出；**零修改 `engineering/eda/` 以外任何文件**）
- **治理状态**：`CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`
- **依赖锚点核验**：
  - 管理锚点：`f5246ac7ec02c99c6141a1f518358347410feaa0` ✅
  - R2 工程锚点：`366076e02ee057fcca0ee8e22cde7943366c8b95`（`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`，`3,358,738 B`，SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`）✅
  - 专项只读引用：`QA=8b83bda3`｜`FW=d1ba1449`｜`SW=d53a5c2c`｜`ME=81c947e3`｜`SCM=0bb61a03`｜`EDA-01=085ed463`｜`EDA-02=984155ea` ✅

---

## 1. 分阶段任务验证状态总表（严格区分 `PASS / FAIL / BLOCKED / NOT_RUN`）

| 阶段 / 子任务编号 | 子任务内容 | 状态 | 退出码 | 实测证据与说明 |
| :--- | :--- | :---: | :---: | :--- |
| **A0-1** | R2 原始归档包、`PCB1/PCB2(A/B)/PCB3` 底座谱系与 `124 vs 187` 警告口径复现对账 | **PASS** | `0` | [`A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md`](A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md)、[`evidence/a0_pedigree_and_warning_truth_table.json`](evidence/a0_pedigree_and_warning_truth_table.json)。证实在挂载 `../footprints/` 下 `61+59+4=124`，未挂载下 `99+88=187`；完整输出 `PCB2` A(`7bb422ea`)/B(`f2d4b2dc`) 逐网铜长差异供 `00`/`01` 签认。 |
| **A0-2** | `AvatarSD/KiSkill` 缺项最小补充说明（不重跑选型） | **PASS** | `0` | 见 [`A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md`](A0_PEDIGREE_WARNING_AND_KISKILL_NOTE.md) 第 3 节（核实 `b27ce9e0`, MIT, 底层路由委托 Freerouting + GUI IPC，不改变选型）。 |
| **A-1** | 修正 `apply_halo_v2_patch.py` 与升级指南 `--pcb` / `--target` 参数不一致 | **PASS** | `0` | `apply_halo_v2_patch.py` 与 `halo_patch_engine_v3.py` 均同时支持 `--pcb` 与 `--target`，`--dry-run` 无需 `--out`。 |
| **A-2** | 7 门禁原子回滚补丁引擎（`halo_patch_engine_v3.py`）及 `01_QA` 独立准入自测集 | **PASS** | `0` | `test_patch_engine_v3_admission.py` **9/9 全通过**（含篡改 PCB/SCH/DRU 哈希拒止、缺原理图显式 `BLOCKED rc=3`、注入短接/错误/悬空警告回滚、无签名拆线与未授权盲埋孔拒止）。见 [`evidence/phase_a_patch_engine_v3_qa_admission.json`](evidence/phase_a_patch_engine_v3_qa_admission.json)。 |
| **A-3** | 面向 `00` `SNAP-0` 的全清单锁定历史迁移候选补丁（双底座就绪，零跳过 SHA） | **PASS** *(DRC/7门禁)*<br>**FAIL** *(历史SI/PI披露)* | `0` | `candidates_snap0_historical_migration/` 备齐 `PCB1` (`116→63`)、`PCB2-A` (`72→44`) 及按 `PCB2-B` 真实哈希重建版 (`65→59`)；诚实披露历史 `EDA-02` 补丁存在细线串电源地，仅供 `SNAP-0` 历史迁移参考。 |
| **A/B-1** | `HALO v3` SI/PI 合规平面 + 分网事务路由隔离实验 + KiCad 10 只读复核 + `QA-01` 差分复核 | **PASS** *(工具/DRC/平面/防细线)*<br>**FAIL** *(整板SI/PI未闭环)* | `0` | `PCB1` `116→89` (`61→61` 警告)、`PCB2-A` `72→58` (`59→59` 警告)、`PCB2-B` `65→59` (`57→57` 警告)；`0` 新增 DRC 错、`0` 细线串电源地、KiCad 9 与隔离 KiCad 10.0.7 `--refill-zones` **100% 一致**、`QA-01` **PASS**。因 `USB/XTAL` 与部分电源焊盘仍受锁铜/通孔墙阻断，整板 SI/PI 诚实判 **FAIL**。 |
| **A/B-2** | 候选阻塞图、禁布区与局部锁铜白名单建议（不在 `SNAP-0` 交正式补丁） | **PASS** | `0` | [`CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md`](CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md)（精确定位 `U1` `Y=7.38 mm` 南侧死锁与 `F.Cu RF_50OHM Y=7.00 mm` 横切根因，给出 4 组高优白名单与 POFV 评估阈值）。 |
| **C-1** | 基于 `00_MASTER` `SNAP-1` 及批准工艺/白名单的正式 `EDA-03` 残局求解与交付 | **BLOCKED** | `2` / `3` | **`WAIT_CONTRACTS_BASELINE_LOCK`、`WAIT_00_SNAP1`、`WAIT_05_VIA_PROCESS_EVIDENCE`、`WAIT_00_APPROVED_WHITELIST`**。遵循跨窗口契约不无限轮询、不在 `SNAP-0` 抢交正式补丁。 |

---

## 2. 跨窗口待输入清单（`WAIT_<artifact>`，解锁 Phase C 唯一条件）

请用户 / 中央调度在 `00`、`01`、`04`、`05` 完成 A0/A/B 阶段后，向 `06_EDA` 传递以下精确路径 + Commit + SHA-256：

1. **`WAIT_01_PATCH_ENGINE_ADMISSION`**：`01_QA` 对 `halo_patch_engine_v3.py` 及 `test_patch_engine_v3_admission.py` 的独立准入结论（`engineering/qa/VALIDATION_API.md` / 验收报告）。
2. **`WAIT_CONTRACTS_BASELINE_LOCK` & `WAIT_00_SNAP1`**：`00_MASTER` 完成电源/I2C/采样/电平及 `J_TAIL_1`/`U1`/`MK1` 必要坐标 ECO 后发布的 **`SNAP-1`** 工程包路径、Commit 与 `contracts/BASELINE_LOCK.json`、`contracts/HARDWARE_INTERFACE.json`（含最终确认的 `.kicad_pcb` / `.kicad_sch` / `.kicad_pro` / `.kicad_dru` / 库表 SHA-256；发布后 `00` 冻结并发修改直至 `06` 交付）。
3. **`WAIT_05_VIA_PROCESS_EVIDENCE`**：`05_SCM` 在 `sourcing/SOURCING_CANDIDATES.csv` / 工艺说明中确认的通孔及**免费盘中孔（POFV）是否可用**证据，以及 `00`/中央对是否允许在 0201/QFN 电源地焊盘启用 POFV 的正式批复（未批复前 `06` 严格维持普通通孔）。
4. **`WAIT_00_APPROVED_WHITELIST`**：`00_MASTER` 针对 [`CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md`](CANDIDATE_BLOCKER_MAP_AND_WHITELIST_PROPOSAL.md) 签发的允许局部拆线重布白名单 JSON（含 `approval_id`；未列入白名单的旧铜 `06` 一律保持锁定不动并如实报阻塞）。

---

## 3. 工具版本、真实执行命令与一键复现入口

- **环境版本**：WSL2 Ubuntu 24.04｜`KiCad 9.0.9`（`/usr/bin/kicad-cli` + `pcbnew`）｜Windows 隔离只读复核 `KiCad 10.0.7`｜`FastRoute v0.1.16`｜Python `3.12`。
- **一键复现全部 Phase A0/A/B 校验与 `SHA256SUMS.txt` 核对**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
  ```

---

## 4. 剩余风险与门禁建议

1. **门禁建议**：
   - `06_EDA` Phase A **工具安全加固门禁**：建议 **`PASS`**（已提交 `01_QA` 独立复核）。
   - 整机 PCB 布线与高速/电源完整性门禁（涉及 `USB_DP/DM`、`XTAL_P/N`、`RF` 50 Ω 线宽及剩余未连接）：维持 **`OPEN / FAIL`**，严禁将候选改善提前计入正式 MASTER，维持 **`NOT FROZEN / NOT FOR FAB`**。
2. **核心工程风险提示**：若 `00_MASTER` 在 `SNAP-1` 不调整 `PCB1` `F.Cu RF_50OHM (Y=7.00 mm)` 横切走向或 `U1 (Y=7.38 mm)` 贴边位置，在禁止盲埋孔条件下 `USB_DP/DM` 与 `XTAL_P/N` 存在物理拓扑死锁，无法仅靠新增走线合法逃出。
