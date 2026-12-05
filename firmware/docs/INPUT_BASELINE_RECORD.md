# ZYD HALO FW-02 输入基线与约束记录（`IC01-R1-B-02`）

- **维护责任人**：`02_FW`（`02-嵌入式固件-FW`，统一通信协议唯一维护者）
- **基线仓库**：`https://github.com/yfei7131-source/aiar-`
- **中央管理基线 (`main`)**：`463ca538407612e8be88fa1afe76e46fcd3cb837`
- **唯一 MASTER 硬件输入**：`ab28e60cec9fb773c69b2308f06a00530b010cae`（彻底弃用旧版 `284696a`）
- **工作分支**：`agent/fw-02`（前序 HEAD：`9a7a83e9d28686cb756dd8e4893bd07287e12479`，候选 PR `#12` 保持 `OPEN`；独占写入 `firmware/` 与 `interfaces/device_protocol/`）
- **治理红线**：**`NOT FROZEN / NOT FOR FAB`**｜`SNAP-1 BLOCKED`
- **本轮签认结论**：**`REWORK`**（`IF-01..IF-09` = `REWORK`，`IF-10` 协议 `v1.1.0` = `PASS` / 保持 `03_SW` 暂停，`IF-11` ESP32-S3 目标编译 = `BLOCKED`）

---

## 1. 绑定上游提交与 SHA-256 核验清单（`463ca538` & `ab28e60c`）

完整机读清单见 `firmware/docs/baseline_manifest.json` 与 `firmware/docs/ic01_r1/FW_HARDWARE_SIGNOFF.json`。

| 来源 Commit | 仓库路径 | 字节数 | SHA-256 |
|---|---|---:|---|
| `463ca538` (`main`) | `STATE.md` | 21,214 | `698013655e08a0493231bbab20af729408dfed0f9b23cb59fb5c610b996c59ea` |
| `463ca538` (`main`) | `research/INT-02/CR01-R5-R6-R3/IC01-R1/CENTRAL_REVIEW.md` | 2,463 | `2d353c701dfa0b96d3f0f7ea8a3eadab25542405615d3bb6e9b9ff792f2cbfd4` |
| `463ca538` (`main`) | `research/INT-02/CR01-R5-R6-R3/IC01-R1/JOINT_SIGNOFF_PLAN.md` | 956 | `04c839d395b61c1ca47818d2d8940cc79351a162a1c38b0173565d8a05f26dc3` |
| `463ca538` (`main`) | `research/INT-02/CR01-R5-R6-R3/IC01-R1/AGENT_INDEX.json` | 1,794 | `d259ab25e091727827dca1004352d33b1ec2278e9a81df3db644f8ab7d657b4f` |
| `ab28e60c` (`00_MASTER`) | `contracts/HARDWARE_INTERFACE.json` (`v1.2.0-ic01-r1`) | 67,663 | `4f37c1f659a028f1d1087ecd5d0d160e735ddb3a0f7cf5723856215c9c4f06f9` |
| `ab28e60c` (`00_MASTER`) | `contracts/BASELINE_LOCK.json` | 31,512 | `5da6c6277add465229d9f1100d8e86338852eaced07963f35555fcdfdb9abdf2` |
| `ab28e60c` (`00_MASTER`) | `engineering/master_r5_r6_r3/ic01_r1_convergence/MASTER_ECO_DELTA.json` | 23,874 | `46c5227d3d1a13fd4158976dbfc6c82cc11e22eabf23f646183f0a4882836fb5` |
| `ab28e60c` (`00_MASTER`) | `engineering/master_r5_r6_r3/eco_staging_candidate/BOM_r6r3_master_integrated.csv` | 15,643 | `8139cf34afe6986a4807a1d284c5150b51d0df44282fc8a48779b6a16aea6f1c` |
| `ab28e60c` (`00_MASTER`) | `PCB1_Right_Main_r6r3_eco_staging.net` / `.kicad_sch` / `.kicad_pcb` | 193,618 / 441,840 / 363,212 | `5e418f38...` / `adb5c2a8...` / `b0c4ae77...` |
| `ab28e60c` (`00_MASTER`) | `PCB2_Left_Sub_30mm_r6r3_eco_staging.net` / `.kicad_sch` / `.kicad_pcb` | 164,184 / 356,271 / 305,763 | `1e110585...` / `f77f5af2...` / `abd913a6...` |
| `ab28e60c` (`00_MASTER`) | `PCB3_Right_Tail_USBC_r6r3_eco_staging.net` / `.kicad_sch` / `.kicad_pcb` | 22,759 / 55,638 / 47,975 | `42776324...` / `6c782914...` / `97a9f68b...` |
| `6b7d4934` (`03_SW`) | `software/app/PROTOCOL_DEPENDENCY.json` (`v1.1.0`, `PAUSED`) | 3,045 | `5287184057c37de6692e8e48b2215dd58f32bf33cc9aa9c8730eac8c44a9d7be` |

---

## 2. 显式阻塞与等待条件（`WAIT_INPUT` / `REWORK` / `BLOCKED`）

1. **`WAIT_MASTER_REWORK_M01_TO_M08_AND_SNAP1`**：须待 `00_MASTER` 修复 `FW02-R1-M01..M08`（4 CRITICAL + 4 HIGH）并发布新快照后，由 `02_FW` 仅针对受影响项执行增量复验与最终 `SNAP-1` 签认。
2. **`WAIT_ESP_IDF_TOOLCHAIN_AND_EVT_BOARD`**：目标 MCU 交叉编译与实板/USB-C 物理验证诚实保持 `BLOCKED`。
