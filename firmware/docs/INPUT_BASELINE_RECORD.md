# ZYD HALO FW-01 输入基线与约束记录

- **维护责任人**：Agent 2（FW-01 嵌入式固件与统一设备通信协议唯一维护者）
- **基线仓库**：`https://github.com/yfei7131-source/aiar-`
- **基线分支 / Commit**：`main` @ `1474a0d8cefc4644b0863ddca523eb2dde71a8f3`
- **工作分支**：`agent/fw-01`（不修改 `main`，不修改正式硬件工程）
- **硬件冻结状态**：**NOT FROZEN / NOT FOR FAB**（INT-02 / CR01-R5-R5 审核 82/100，T02 电源及 5 组 RFQ 仍待整改；INT-03 未放行）

---

## 1. 基线输入文件与 SHA-256 校验记录

机读清单同步保存于 `firmware/docs/baseline_manifest.json`。

| 仓库路径 | 字节数 | SHA-256 |
|---|---:|---|
| `STATE.md` | 12,804 | `f61eac8afb7bd9bad4fe032463599b5fdbed11bd078b1fda0f8cf298fb731568` |
| `research/INT-01/R0/STATE.md` | 3,409 | `b28252295ff35df619c71150f93c85b899813a09d21ce39fe465407655a7a5a5` |
| `research/INT-01/R0/MANIFEST.json` | 3,197 | `c6d188d40e153ebf65b18db2710489603f02f88270198092a6b5059d4d4bc0ff` |
| `research/INT-01/R0/extracted/INT-01D/csv_exports/selection_scoring.csv` | 1,305 | `21c4568e11eea92bfc590130159ec63ca264b091ca7ae3f4445b73ebfb233145` |
| `research/INT-01/R0/extracted/INT-01E/INT-01E-HW_OPT_Package/06_Technical_Gates_and_Blockers.csv` | 4,099 | `e2bcf96b00093617bb1bcb8947ef06c7fabb4cf890173e14c818843802530b28` |
| `research/INT-01/R0/extracted/INT-01F/WORKLOAD_ESTIMATE.csv` | 5,610 | `62f23c19a25a57ddd0a2244c54005140b398816a3eecc472a94b635c62e05bc7` |
| `research/INT-02/CR01-R5/REVIEW.md` | 2,257 | `9217c24a3f828260579f4b48a09d35816011dc57a4fd9e3e870e4883b4a4206b` |
| `research/INT-02/CR01-R5-R4/ZYD_HALO_INT-02-CR01-R5-R4_Core_Closure_Package.zip` | 68,279 | `7f54000c8b74ffc7823fecd6e3a16881cb848affd88e4bea0c4a8aae066753f9` |
| `research/INT-02/CR01-R5-R5/PRE_REVIEW.md` | 2,971 | `46a3776d2b1b7150cd2fefaa79d8c17721301a8a079d1cbcfa085b7b707bfad5` |
| `research/INT-02/CR01-R5-R5/LOCAL_REVIEW.md` | 3,064 | `2a95cb155397c35b55ef715537a7bff979c4e25691bc49132dac3125f579e86f` |
| `research/INT-02/CR01-R5-R5/ZYD_HALO_INT-02-CR01-R5-R5_Targeted_Closure_Package(1).zip` | 79,356 | `e5396a375c540150a27f68f527373ee3394811926409c25f3128d69cf8112e85` |
| `research/INT-02/CR01-R5-R5/r5r5_run_kk1ja6z__RESULTS.zip` | 2,182,147 | `475aceccf1ba403f144b2c33e36177708e49335179ffe4eae8c099ec059ca4ed` |
| `research/INT-02/CR01-R5-R6/GEMINI_TASK.md` | 4,049 | `a3ee8f763509d43da53e7f039fd5064c67ae658763437e415d3c95e578d07bdd` |

### 归档包内关键引用子文件（已校验哈希）
- `R5-R4/.../BOM_51lines_inherited_r5r4.csv` (`1c1a15abbb369bd6f213e15f410268b71167a954bd7d5af8c1f70811703b4bc1`)
- `R5-R4/.../WP1_tb5_ic_uvlo_margin_and_acceptance.csv` (`547335015f882ba0f973d854b025962b1b6305038b2e54c097d1e9d8ce4e8f06`)
- `R5-R4/.../WP3_critical_net_connectivity_matrix.csv` (`e508061d5f1d429d377c1b3021c4e9dff1028540bb5493fea81349490c4405f7`)
- `R5-R4/.../WP4_4battery_thermal_joint_solved.csv` (`363815633e593f5234e9b75cd9b241ee53be98190190a380fde758730a4f72b0`)
- `R5-R5/.../T02_power_acceptance_thresholds.csv` (`bd1f5fa1f4119dd72be5d139acec05f831ea9eba7932f7b50a0072afa9bd492a`)
- `R5-R5/.../T03_a0_a1_interface_icd.csv` (`3c7b225de1b6b5db5af7192ea18239717a00e8ef3364b59a0434cb9de6076b6b`)
- `R5-R5/.../T05_bom_delta_r5r4_to_r5r5.csv` (`ab92a5806406d2a679d1423f64f1474afba833da8a51779c37d268a3f27233c3`)

---

## 2. 固件必须严格继承的产品约束（D01—D07）与未冻结边界

| 编号 / 域 | 已确认方向 / 候选基线 | 固件设计影响与未冻结红线 |
|---|---|---|
| **D01（2+1 架构与统一 USB-C）** | PCB1 右主板、PCB2 左副板、PCB3 右尾板；单 USB-C 在 PCB3（充电、数据、维护、升级）；眉框 FPC 供电+通信；左右独立分布式充电；近耳双麦。 | 固件不假设双 USB-C，将充电/数据/维护/DFU 收口到统一 `hal_usbc` 抽象；不写死板间 FPC 引脚编号。 |
| **D02（结构与集成度）** | 140×40 mm 镜框，145 mm 镜腿，01005 下限（禁 008004）。 | 固件与通信协议保持紧凑内存 footprint（无动态堆碎片），兼容小 RAM/Flash 候选。 |
| **D03（四电池架构）** | 左右各 1 颗固定基础电池 + 1 颗可拆续航电池，共 4 颗（`PACK-142`/`PACK-149`/`PACK-149-HR` 均未冻结；保留后头围 `PACK-EXT` 兼容概念）。 | 固件电池管理器必须原生建模 **4 颗独立电芯槽位**（`RIGHT_BASE`, `RIGHT_DETACHABLE`, `LEFT_BASE`, `LEFT_DETACHABLE`）以及 `EXT_ID` 附件识别，容量/化学截止电压参数化，不得锁死单一容量。 |
| **D04（电源优先级与硬件安全红线）** | 可拆优先供电、基础电池备用辅助；按 SOC/温度/负载动态充电；独立保护、防倒灌、故障隔离、湿态保护；热插拔不断电目标、安全优先降载。 | **硬安全红线**：电池过充/过放/过流/短路（`BQ29700/BQ29703`+`CSD85302L`）、防倒灌、限流及湿态 `<10ms` 切断（`TLV7031`+`TPS22919`）必须由**硬件独立保障**，固件严禁作为唯一安全保护机制；固件负责 3.20 V 软件截止（保证 ESP32-S3 ≥ 3.095 V > 3.00 V VDD_min）、热插拔降载、故障锁存与上报。 |
| **D05（被动散热与温控）** | 被动散热、多区测温（4 电芯 NTC + 2 皮肤 NTC）、35 °C 环境下 41 °C 表面温控目标；眼镜采集 + 手机处理推流；允许安全范围内降流/降频/降帧及保护停机。 | 固件温控治理器内置 6 路 NTC 采样抽象、分级降载阈值（Warn/Derate/Critical/Shutdown）和模式功耗上限（`M0` 220 mW、`M1` 480 mW 等）。 |
| **D06（成本与重量）** | A0 QTY=1 现金 ≤ 3000 元（向 2000 元优化），A0/A1 整机 ≤ 50 g。 | 避免引入额外高功耗协处理器依赖；优先复用 ESP-IDF / 标准协议栈基础设施。 |
| **D07（A0 无显示、A1 零改板升级）** | A0 无显示；眉框 FPC 预留 2× DF40C-20P（`ICD-01`–`ICD-07`）；U4 优先、U1 备选，均未冻结；D08 仅提案未批准。 | 固件与通信协议将 A0 核心与 A1 光学插件解耦；`OPT_DET` / `EXT_ID` 控制高功耗 AR 档位硬锁；AI 返回支持 `a0_fallback: "audio_tts"` 降级策略。 |
| **主控候选（未冻结）** | `ESP32-S3FH4R2`（R5-R4 BOM U5-01：4MB Flash / 2MB Quad PSRAM） vs `ESP32-S3-PICO-1-N8R2/N8R8`（8MB Flash / 2–8MB PSRAM） vs 远期 A1 `STM32N657`。 | **严禁自行冻结主控型号或 GPIO 引脚**。所有硬件绑定通过 `bsp_board_config_t` 配置表抽象；默认未冻结引脚均设为 `HALO_PIN_UNASSIGNED (-1)`；注明 4MB Flash 在 Wi-Fi+BLE+双区 OTA 下的分区紧张风险。 |
| **摄像头/音频/无线（未冻结）** | 摄像头：`OV5640-DVP` 或 `GC2145` + 眉框硬件隐私 LED 互锁；音频：2× `ICS-43434`/`INMP441` + 2× `MAX98357A` + 2× `0712`（RFQ-05 待回执）；无线：2.4 GHz BLE 5.0 2M + Wi-Fi 4（无原生 Classic BT HFP）。 | 明确区分 **BLE 控制通道** 与 **Wi-Fi 媒体数据通道**；摄像头在硬件隐私互锁未实板验证前默认返回 `ERR_PRIVACY_UNVERIFIED`（绝不伪造真机拍摄）。 |
