# ZYD HALO FW-02 上游输入基线锁定记录（`IC01-R1-D-VERIFY-02`）

- **执行窗口**：`02_FW`（`02-嵌入式固件-FW`）
- **仓库**：`https://github.com/yfei7131-source/aiar-`
- **工作分支**：`agent/fw-02`（本轮起始 HEAD：`f6c03fb2c6eddce65eba578de4e1580f0f588762`，PR `#12` 保持 `OPEN`）
- **中央管理基线（`main`）**：`5598c9f9df619263907b5635363e2d331b556205`
- **唯一 MASTER 固定输入（`agent/master-r5-r6-r3`）**：`3d4ce32749dae698642bde1d545bfbd4ad7fc2ce`
- **治理红线**：`NOT_FROZEN_NOT_FOR_FAB`；不冻结 `D08-B`；不修改 MASTER/EDA/ME/SCM/APP 工程；不合并 `main`。

## 核心固定只读输入 SHA-256 核验

| Commit | 仓库相对路径 | 字节数 | SHA-256 |
|---|---|---:|---|
| `5598c9f9` | `STATE.md` | 27154 | `dc632d7c14e52f67cdbc4ed3764856a9b69c8910638fa2db2ece58899e2c30d1` |
| `5598c9f9` | `research/INT-02/CR01-R5-R6-R3/IC01-R1-D/CENTRAL_REVIEW.md` | 4226 | `d64fa2152b0012c43eb33099d009b216bc08eea4927fd36cee52a81029301c44` |
| `5598c9f9` | `research/INT-02/CR01-R5-R6-R3/IC01-R1-D/NEXT_TASK_PLAN.md` | 1893 | `7ce46c5bf695cab2f133c6c4e7304765f0324f5f189d419888bd61f99a1cbbc0` |
| `3d4ce327` | `contracts/HARDWARE_INTERFACE.json` (`v1.4.0-ic01-r1d`) | 48468 | `5e740a1b8bb9c406f5865a8ce9c68307d4a08a70095d0e060a9f19db60696b7a` |
| `3d4ce327` | `contracts/BASELINE_LOCK.json` | 33048 | `dc5d7d7fce25c75e273c66f296b599fa9b66b5663e8ba08761e13000ae1005e0` |
| `3d4ce327` | `engineering/master_r5_r6_r3/ic01_r1d_closure/POWER_M09_T02_NATIVE_RESULTS_R1D.json` | 16097 | `78e342ef16bf8fc529a9394a47dcadd6ad8c1dfb6f81955cf3fb1b99450f8ecd` |
| `3d4ce327` | `engineering/master_r5_r6_r3/ic01_r1d_closure/D08B_AND_FAST_SHED_ENGINEERING_REPORT_R1D.md` | 3994 | `f4b5cc16f8179f0b2adf884ab5eda1971d31290eae2e1fa12f2d783ee2b614e2` |
| `3d4ce327` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.net` | 253979 | `7ee8ed2b10280e091a6bd3ec7e50880d9e05389d79b3281d30a4718812880fbd` |
| `3d4ce327` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.net` | 193409 | `579717679426b86e361fbdac999f89729f7405b5aef6ccd2a7d29ed2400d5099` |
| `3d4ce327` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.net` | 28927 | `40fcdbd35095ad4fda63919997141e34a09892424dc102a29fe24ec1b5001050` |
