# HALO EDA Executor v2 升级指南与 R5-R6-R2 干净增量补丁说明

> **定位**：面向 Agent 0 与后续 `HALO EDA Executor` 维护者的可复用增量交付清单。所有补丁均独立存放于 `engineering/eda/EDA-02/patches/`，**未修改 `research/INT-02/CR01-R5-R6-R2/` 主工程**，由 Agent 0 按需选择性应用。

---

## 1. 面向当前 `R5-R6-R2` 主工程的 2 份已验干净增量补丁

两份补丁采用 `halo_eda_patch_v2` 格式，经 [`../scripts/apply_halo_v2_patch.py`](../scripts/apply_halo_v2_patch.py) 与 [`../scripts/repro_eda02.py`](../scripts/repro_eda02.py) 完整回放验证（原始日志见 [`../evidence/t05_patch_roundtrip_verification.json`](../evidence/t05_patch_roundtrip_verification.json)）：

| 目标板 | 补丁文件 | 字节 / SHA-256 | 增量内容 | 回放验证结果（强制铺铜复灌） | 存量篡改 / `QA-01` / 制造终审 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PCB1**（右腿主板） | [`PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json`](PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json) | `41,184 B`<br>`d963e6e13d3b0a09a259c357cc8c0f6d45f1076f67d183c308dc21ff2fa0454f` | `+217` 走线、`+23` 过孔、`+6` 实心铺铜区（11 个网络：`GND, VSYS, VBUS_5V, RF_50OHM, RF_ANT, I2C_SCL, I2C_SDA, CSA_IN_RR, G_CHG_RB, G_CHG_RR, HP_NODE_RB`） | 未连接 **`116 → 63` (`-53`)**<br>DRC 错误 `0 → 0`<br>短接 `0 → 0`<br>警告 `99 → 99` (`+0`) | `0` 篡改 / **PASS** / **PASS** |
| **PCB2**（左腿副板） | [`PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json`](PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json) | `17,520 B`<br>`3ffbdd0256c6f6b51d57aaf788ceeb154244855cff304806e8a7e632f6dd8b26` | `+79` 走线、`+17` 过孔、`+6` 实心铺铜区（4 个网络：`GND, VSYS, DET_L_REM, GATE_REV_LR`） | 未连接 **`72 → 44` (`-28`)**<br>DRC 错误 `0 → 0`<br>短接 `0 → 0`<br>警告 `88 → 88` (`+0`) | `0` 篡改 / **PASS** / **PASS** |
| **合计** | 2 份 JSON | `58,704 B` | `+296` 走线、`+40` 过孔、`+12` 铺铜区 | 未连接 **`188 → 107` (`-81`, `43.09%`)**<br>**`0` 新增 DRC 错误 / 警告 / 短接** | **`0` 存量篡改 / 全 PASS** |

### Agent 0 应用命令（EDA-03 已统一 `--pcb` / `--target` 双参数并升级为 7 门禁原子回滚引擎）

> ⚠️ **安全加固说明（EDA-03 Phase A）**：`apply_halo_v2_patch.py` 已接入 [`../../EDA-03/tools/halo_patch_engine_v3.py`](../../EDA-03/tools/halo_patch_engine_v3.py)，同时兼容 `--pcb` 与 `--target` 参数（`--dry-run` 下无需传 `--out`），强制校验目标 `.kicad_pcb` / `.kicad_sch` / `.kicad_pro` / `.kicad_dru` / 库表 SHA-256，强制执行原生 `--schematic-parity`（缺原理图返回 `BLOCKED` 退出码 `3`），并在新增短接/错误/警告、未连接退化、越权铜变更或规则/网表变化时自动丢弃临时副本原子回滚。`SNAP-0` 历史迁移强化版补丁见 `engineering/eda/EDA-03/candidates_snap0_historical_migration/`。

```bash
# 1. Dry-run 预检（同时兼容 --pcb 与 --target，无需 --out，不落盘，退出码 2=NOT_RUN）
python3 engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py apply \
  --pcb <TARGET_PCB1.kicad_pcb> \
  --patch engineering/eda/EDA-03/candidates_snap0_historical_migration/PCB1_Right_Main_r6r2_snap0_migration_v3.json \
  --dry-run

# 2. 原子验证并写入目标输出路径（支持 --target 或 --pcb，7 门禁全过才原子替换落盘）
python3 engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py apply \
  --target <TARGET_PCB1.kicad_pcb> \
  --patch engineering/eda/EDA-03/candidates_snap0_historical_migration/PCB1_Right_Main_r6r2_snap0_migration_v3.json \
  --out <OUT_PCB1_patched.kicad_pcb> \
  --report <OUT_PCB1_audit_ledger.json>

python3 engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py apply \
  --target <TARGET_PCB2.kicad_pcb> \
  --patch engineering/eda/EDA-03/candidates_snap0_historical_migration/PCB2_VariantA_7bb422ea_snap0_migration_v3.json \
  --out <OUT_PCB2_patched.kicad_pcb> \
  --report <OUT_PCB2_audit_ledger.json>
```

---

## 2. `HALO EDA Executor`（`085ed463` → `v2`）4 项最小必要改进清单

参考实现已完整落盘于 [`../scripts/halo_v2_hybrid_router.py`](../scripts/halo_v2_hybrid_router.py) 与 [`../scripts/apply_halo_v2_patch.py`](../scripts/apply_halo_v2_patch.py)，相较 `EDA-01` 基线（`085ed463`）仅引入以下 4 项经实板证实高收益的定向升级：

1. **动态板级禁布区解析（修复 PCB1 硬编码 Bug）**：
   - **根因**：`EDA-01` `router_6l_hdi.py:1501-1506` 在 `keepouts=None` 时默认注入 PCB1 的 `ANT1_RF_KEEPOUT (0..5.25, 0..4.10)` 与 `DN_PCB1_1`，导致通用 Gate-0 测试板走线受阻及 `PCB2` `In4.Cu` 地平面被误挖。
   - **改进**：改为按板标识/外部参数动态加载禁布区（`_board_keepouts_mm(board_key)`），并用单一 L 形多边形替代双相邻铺铜区，避免 `zones_intersect` 错误。
2. **6 层实心铺铜（`ZONE_CONNECTION_FULL`）与 `halo_eda_patch_v2` 补丁持久化**：
   - **根因**：外层铺铜若采用默认热焊盘（Thermal Relief），会在窄板密集 0201 焊盘区触发 `19` 项 `starved_thermal` DRC 错误（`PCB1=12, PCB2=7`）；且 `EDA-01` `patch_engine.py` 未记录 `pad_connection` 属性，导致补丁回放失败回滚。
   - **改进**：采用 `GND (In4/In1/F/B)` + `VSYS (In3/In2)` 全实心连接并强制 `island_removal = always`，同步升级补丁 Schema 为 `halo_eda_patch_v2` 完整保留铜区连接属性。
3. **按网络级全有或全无事务化 `FastRoute v0.1.16` 适配器 + 悬空铜清理**：
   - **根因**：KiCad Specctra DSN 导出丢失 `81.8%` `.kicad_dru` 规则（尤其 `hole_clearance 0.20 mm`），裸跑 FastRoute 产生 `216` 项 DRC 错；若逐线段删错会打断走线制造孤岛（`unconnected` 反向恶化）。
   - **改进**：通过平衡括号 S-expr 注入网络类与禁布区，导入 SES 后立即执行原生复灌 DRC，对任一违规网络执行**整网级事务回滚（`net_level_rollback=True`）**，再交由 `HALO` 6L 连续几何 A*（`max_states=100000`）做精细补全，末尾执行 `prune_dangling_new_copper()` 确保 `0` 新增 `track_dangling` 警告。
4. **后续代际与契约加固（Roadmap，非本次强制重构）**：
   - **接口代际升级**：将 SWIG `pcbnew` 写层逐步迁移至 KiCad 9/10 官方 IPC API（`kipy`）+ `kicad-cli`，规避类似 `Novin3dp v2` 在 KiCad 9.0.9 崩溃的跨版本 SWIG 断链风险。
   - **工程契约借鉴**：引入 `easyeda-agent` 的 `save → reload → readback` 写后复核及 `ordered-path-proof` 验证口径，保障多 Agent 并发操作下的可审计性。
