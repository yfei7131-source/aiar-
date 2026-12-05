# ZYD HALO FW-02 上游输入基线锁定记录（`IC01-R1-C-VERIFY-02`）

- **执行窗口**：`02_FW`（`02-嵌入式固件-FW`，唯一设备通信协议责任人）
- **仓库**：`https://github.com/yfei7131-source/aiar-`
- **工作分支**：`agent/fw-02`（起始 HEAD：`77ff499434d67cc8094db820ef6042b7a71ef368`，PR `#12` 保持 `OPEN`）
- **中央管理基线（`main`）**：`c07bf949cba802f962a12e9d8d50810e81f4612f`
- **唯一 MASTER 固定输入（`agent/master-r5-r6-r3`）**：`8e0a2cee97a2b8948fa9090ac93d2801814a4d3d`
- **治理状态**：`NOT_FROZEN_NOT_FOR_FAB`（不合并主干、不冻结硬件、不修改正式硬件、不启动 `03_SW`）

## 已核验的只读输入文件与 SHA-256 绑定

| Commit | 仓库相对路径 | 字节数 | SHA-256 |
|---|---|---:|---|
| `c07bf949` | `STATE.md` | 23729 | `5e5d6992934fec3100acb63aca4492c127a6d3c5d6f0a37ae905c24c3cc305b2` |
| `c07bf949` | `research/INT-02/CR01-R5-R6-R3/IC01-R1-C/AGENT_INDEX.json` | 1469 | `6a56e03a02d5339a9b2e1944abcae2e5a53cced9d6bbd87d4d0b2a10d97238f2` |
| `c07bf949` | `research/INT-02/CR01-R5-R6-R3/IC01-R1-C/CENTRAL_REVIEW.md` | 4009 | `e9f5454412ce2576cad70f0f5b6307c3ce8eeda4ac7ec0c54e0bf5e71d4a9892` |
| `c07bf949` | `research/INT-02/CR01-R5-R6-R3/IC01-R1-C/VERIFY_TASK_PLAN.md` | 3175 | `762d8fa0cf437a44eefbdaab79315f813753bd81bd6aefeb86ffdd68205c1243` |
| `8e0a2cee` | `contracts/BASELINE_LOCK.json` | 33566 | `87a67877d0b161cd1651cc22e3051ec2dadcf347a205449b06556ebb2aac9afa` |
| `8e0a2cee` | `contracts/HARDWARE_INTERFACE.json` | 74528 | `6e4c1968398c50733e05d4014dfed96865052913da027d9fb70fc68b4d26f680` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/CENTRAL_ECO_CLOSURE_MATRIX.csv` | 10492 | `92c2ed4949f157db874219000f9640220f2039803c1d78eeaf14c3e803b6b895` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/REAL_PIN_MAPPING_AUDIT.json` | 25462 | `4c12f7db999f9def124442022306ad2c1f9114636aaad1f2b2a2a7eb9ae31fde` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/COMPONENT_DATASHEET_EVIDENCE.json` | 12640 | `8af886b55c2662bd578ac26c585743ca013bdd64162017d9066c96beb9bc7903` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/D08B_UNIFIED_CRITERIA_PROPOSAL.md` | 12090 | `eccfd5b0e5c21e25e661c031bafbbc8bf8c05c98f05d6abf95dbf70b708cda70` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/POWER_M09_T02_NATIVE_RESULTS.json` | 16031 | `65d4b6b6020195f191e368f37cc0b57d43881b665f23d719d7773cbeac5ef162` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/ic01_r1c_closure/UPDATED_BOM.csv` | 17212 | `668c76393a0b6d8e41cc6ef3df6a306aaea4c930028c5ef3ce3ded43e5d0053d` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.net` | 236930 | `b3790beb9096912ed607d76d8a1ec82c9ebb8b7340b68a2b9670e8d8681036fb` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.net` | 187086 | `a83d38035a79ca2b43d4dcad6e3772bb0cbd4a675837424e089230c24ed87b32` |
| `8e0a2cee` | `engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.net` | 28903 | `629a7401dec8efb639d971e7a78a788896a4fdfaeec0bb1fb979800517a6486b` |
