# ZYD HALO SCM-02｜增量 BOM 差异报告（R6-R1 → R6-R2）

- **R6-R1 基准**：60 行，单套净物料 ¥2065.37，名义现金 ¥2733.22，质量 40.136 g
- **R6-R2 基准**：60 行，单套净物料 ¥2066.35，名义现金 ¥2736.72，质量 40.136 g
- **R6-R1 → R6-R2 净差额**：单套物料 `+¥0.98`，名义现金 `+¥3.50`，质量 `+0.000 g`

## 1. R6-R1 → R6-R2 逐行变更（共 4 行变化，仅 1 行现金变动）

| BOM行 | 变更类型 | R6-R2 MPN | 现金变动(CNY) | SCM-02 真实供应与规格审计结论 |
|---|---|---|---:|---|
| `U5-05A` | 描述/规格更新 | `TLV3201AIDCKR` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05B` | 描述/规格更新 | `DMP2160UW-7` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05D` | 描述/规格更新 | `MMDT3906V-7` | +0.00 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
| `U5-05H` | 描述/规格更新 | `GRM0335C1H470J / 4R7C / GRM0335C1E472JE01 (C0G 4.7nF) / R71A103K` | +3.50 | 保留 `UNDER_REWORK` 硬锁定；详见 `SOURCING_CANDIDATES.csv` 审计警告 |
