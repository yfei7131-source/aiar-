# ZYD HALO SCM-02（R5-R6-R3）｜增量 BOM、六层通孔/POFV/HDI 工艺与真实含税现金闭环

- **执行窗口**：`05_SCM`
- **独立分支**：`agent/scm-02`（候选 PR，**不合并 `main`**）
- **独立目录与唯一契约**：`sourcing/`；唯一写入 [`sourcing/SOURCING_CANDIDATES.csv`](SOURCING_CANDIDATES.csv)（`SCM-02-v2.0`，33 条）
- **锚点基线**：`main` @ `f5246ac7ec02c99c6141a1f518358347410feaa0`｜R2 工程 @ `366076e02ee057fcca0ee8e22cde7943366c8b95`｜继承 `SCM-01` @ `0bb61a0365580cce815f883fd13f7c383b189379`
- **治理状态**：`NOT FROZEN / NOT FOR FAB / NO UNAUTHORIZED RFQ OR PURCHASE / 5_RFQS_BLOCKED / UNDER_REWORK_LOCKED`

---

## 核心交付摘要（Phase A/B 已完成，零依赖阻塞清晰标记）

1. **R3 默认六层普通通孔 vs 付费 POFV vs 盲埋孔 1 阶 HDI 评估**（[`PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md`](PCB_PROCESS_AND_HDI_COST_EVALUATION_R3.md) + [`data/pcb_process_matrix_r3.json`](data/pcb_process_matrix_r3.json)）：
   - **正式废止**历史 ¥150 免费盘中孔三拼板假设与 **`¥266.78` / `¥263.28` 虚假预算余量**。
   - 实板字节审计暴露：R6-R2 三板 `267` 颗过孔中 **`91` 颗（34.1%）钻孔位于 SMD 焊盘内**，且全部为 `0.35/0.20 mm`（环宽 `0.075 mm` < 常规 `0.10 mm` 标准安全环宽）。
   - 给出 R3 默认通孔可制造规则（`0.09–0.10 mm` 线宽间距、`0.20/0.40 mm` 安全通孔、邮票孔禁 V-Cut、91 颗焊盘内过孔外移或申批付费 POFV）及 `PCB3` 降 4 层降本方案（付费 `2×6L+1×4L` = `¥560` vs 3 款全 6L 分单 `¥1,140` vs 1 阶 HDI `¥4,880`）。
2. **R3 增量 BOM 与 QTY=1 真实含税现金模型**（[`QTY1_CASH_COST_MODEL_R3.md`](QTY1_CASH_COST_MODEL_R3.md) + [`QTY1_CASH_BREAKDOWN_R3.csv`](QTY1_CASH_BREAKDOWN_R3.csv) + [`INCREMENTAL_BOM_R3_ECO.csv`](INCREMENTAL_BOM_R3_ECO.csv)）：
   - 真实付费 6L 通孔未优化基线 `R3-S1 = ¥3,564.32`（PACK-142，**超 ¥3,000 红线 `-¥564.32`**）。
   - 推荐可执行稳健路线 `R3-S2B`（付费 `2×6L+1×4L` + 精选核心 SMT + LCSC 替料 + ME-01 采纳的 `MECH-05/11` 零模具结构）= **`¥2,919.49`**（PACK-142，`+¥80.51` 余量）/ **`¥2,994.49`**（PACK-149）；双钢网自焊 `R3-S2C` = **`¥2,761.79`**（`+¥238.21` 余量）。
   - 5 组 RFQ 闭环假设情景 `R3-S3 = ¥2,583.79`（仍距 ¥2,000 目标 `+¥583.79`）；P90 高风险上界 `R3-S4 = ¥5,099.64`；1 阶盲埋孔 HDI `R3-HDI = ¥7,319.49`（硬违例）；QTY=5 小批均摊 `R3-S5 = ¥1,436.41/套`（明确区分非 QTY=1）。
   - **全部情景正式供应商报价占比诚实记为 `0.0%`**（5/5 RFQ 维持 `BLOCKED_NO_FORMAL_QUOTE`）。
3. **关键供应链/规格书纠错（交付 `00_MASTER`）**：
   - `U5-05B` (`NTS2101PT1G`) 官方手册实为 **`-8.0 V`**（非 R6-R2 误标的 `-20 V`），`DMP2045U-7` 实为 SOT-23 **`1.10 mm`**（超 0.95 mm 限高）；
   - `U5-05D` (`MMDT3906VC-7`) DigiKey 仅 5 颗/LCSC 0 库存，推荐充裕现货 `onsemi NST3906DXV6T1G`（23,500+）；
   - `U5-05A` 开漏 UVLO 比较器首选 `MCP6566T-E/LT`（56,400+ 现货）；
   - `FW-01` `ESP32-S3-PICO-1-N8R8` LCSC 0 库存警示（若升 8MB Flash 仅 `N8R2` 在 DigiKey 有 ~620 颗现货），同步核价 `PCA9306DCUR`（1.8V 电平转换 `+¥14.76`）与双 I2C 总线（`+¥0.00`）vs `TCA9543APWR`（`+¥18.02`）。

---

## 一键复现验证

```bash
python sourcing/tools/run_scm02_verification.py
```

- 交接、依赖 Commit、`WAIT_<artifact>` 阻塞清单与门禁建议：[`SCM02_HANDOFF_AND_GATES_R3.md`](SCM02_HANDOFF_AND_GATES_R3.md)
- 五组 RFQ 审计：[`RFQ_5GROUPS_CLOSURE_AUDIT_R3.md`](RFQ_5GROUPS_CLOSURE_AUDIT_R3.md)
- 文件完整性哈希清单：[`SHA256SUMS.txt`](SHA256SUMS.txt)
