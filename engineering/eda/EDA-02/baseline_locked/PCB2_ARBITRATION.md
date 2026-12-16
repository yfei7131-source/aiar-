# PCB2 权威基线前置仲裁记录（R5-R6-R2 MASTER）
1. 候选 A（`executed_inputs/.../PCB2_Left_Sub_30mm_r6r2.kicad_pcb`，287430 B，SHA256 `7bb422ea4486f95d49a723538a9045a94cf5467367320c78e1edecb0ff203aa8`，17:16:22）为原生 DRC（17:28:44）及 `RESULTS_SHA256SUMS.txt` 实际输入。
2. 候选 B（`01_hardware_kicad/.../PCB2_Left_Sub_30mm_r6r2.kicad_pcb`，289760 B，SHA256 `f2d4b2dc132d814e2948bb8ab33db4297ae7eeed941bc3109d52cd8fa75caf98`，17:29:12）在 DRC 后被覆写且未重跑验证。
3. 经 `QA-01` `diff_pcb_pair(A->B)` 实测，候选 B 触发 **FAIL（20 项 `DIFF_NET_COPPER_REDUCED` 错误）**，直接清空 `G_DSG_LB`（9→0）、`I2S_DOUT`（13→0）、`SPK_L_N`（30→0）并删减 17 条既有已布通网络铜线。
4. 两者原理图网表一致性完全相同（均 0 焊盘网络差异，199 项既有 `net_conflict` 一致），但仅候选 A 保持 100% 存量铜完整性且精确匹配 `REVIEW.md` 基线 `N_base = 116 (PCB1) + 72 (PCB2) = 188`。
5. **仲裁裁决**：锁定**候选 A（`executed_inputs` PCB2）**与 **PCB1（两路径字节一致，`d43736d9...`）** 固化至 `baseline_locked/` 作为 EDA-02 唯一实验基线。
