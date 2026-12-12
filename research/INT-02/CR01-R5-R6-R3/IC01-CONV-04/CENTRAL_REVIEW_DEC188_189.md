# IC01-CONV-04｜中央独立限定验收及集中根因登记｜DEC-188～189
负责人已批准，项目日期2026-12-13 UTC+8。归档PASS，技术REWORK_SCOPED；不晋升、不自动关闭历史缺陷。中央父4119fa83f71b7a1f6e15bd690da8883cc04f55fb。原合同Blob 0c12dd69c5bbf983bac61202de6d4f30058c0f82不变。
## 1. 实际归档及固定版本
用户上传 ZYD_HALO_CONV_04_SAFETY_ICD_00_DELIVERY.zip 94753 bytes，外层两成员CRC通过；内包94940 bytes，独立SHA256 9aeef08852d3589c5dc839ef96c0f746542afc2458aaf0f509c01b089acefe99，17成员CRC通过。Manifest15/15、SUMS16/16；中央实际按原始字节计算Git Blob SHA1，与固定远端Compare 17/17匹配。工程候选 14478d6e5f73535b280206c7b9297110ed45e1ca / Tree 3309cc7ea7b8719077dc3d34edd9f61324da7bed，父d25f68e908f91cd8f4fb0341f8173818b3308e68；ahead1/behind0、17授权新增0外。05固定6413ffaf2c5bbd38785ba6894979b796e631a1f4只读；原RFQ Blob b2414d8d76b470dac3d2500fcdb912c85b7087db，EVIDENCE_01_REGISTER.json Blob 780179fe4406f81b2ab49832366b95b8d52dac96实际核对。原二进制包由用户交付，未把该ZIP上传GitHub，远端完整工程成员可追溯。
- COMMANDS_AND_EVIDENCE.json 3df280eb63200c4e366c31f6505f4fec98558dba
- EDA_KNOWLEDGE_REVIEW.json 5265b6c50824786e5023c1d2e1b220199cb56f9c
- MANIFEST.json ec9199e022307959a18158dbdaf332b071acbf8e
- NEXT_ACTIONS.json a51f495bfbfe02b573eee3eb2568b4e75a96dff8
- README.md a3d0a78555e39e6c440b4b3b1b0fda59298d8a70
- SAFETY_CONTRACT_DRAFT.json 18b2d26044af0386c3daebf420b08591cfc4b7ca
- SHA256SUMS.txt 79015a89285dafd679dec489aa450133c214eb48
- SIGNOFF.json 0fb4b660f7240e78b15621ac939b5da8393edb7e
- SOURCE_INDEX.json 67b63ecdf27bf7a2941ed19660cdf5f3a8890caa
- SYSTEM_ICD.json 1b56fddde4c0a785139312a184cabb584579d9b0
- VALIDATION_RESULTS.json eadddcb6251f175c813eb09f42d132d49ee74832
- VENDOR_EVIDENCE.json e26e8d3d004f9ab8e934b45f68a006bf1843125d
- candidate_validators.py a997ce49917f98dbf2082c2d11b007f505010114
- run_all_safety_icd_01_verify.py 5beb495cfab93e9c7022a5994adc70d5100d06b6
- scripts/build_safety_icd_01_docs.py 9e43e4de27e8767feaeba3df321bbb03f1c47531
- scripts/seal_safety_icd_01_delivery.py 25e00d8c7e181f09b1fbabc64993f30a554658f8
- scripts/test_safety_icd_01_candidates.py cb16f1e10b97c62a7ea46be4d962c5cdbd3277fc
## 2. 中央真实运行及缺陷
隔离解包，Python -B run_all_safety_icd_01_verify.py --mode readonly：PASS，15/16/17，archive_hashes_unchanged=True。首次独立解包 --mode revalidate --out-dir 外部目录：实际17/17 PASS，缺少同级req_conv_01导致G01_05被静默省略。中央恢复用户上一轮固定原始内包（SHA256 733445a9c9b2b339c18c098763b4d6d536695e054b0ba949e9aa13c09b16de8d 的原交付），同级路径再执行：rc0，18/18 PASS、archive_hashes_unchanged=True，实际stdout "[CONV04_CANDIDATE_TESTS] 18/18 PASS | all_pass=True | wall_ms=10.35"。只读归档不变性限定接收，不把17/17视为18项完整通过。新增9个隔离合成边界控制均复现：8次错误PASS、1次OverflowError。下面为本次真实复验摘要；不是原始设备运行或完整历史原始日志。
- CONV04-GPT-01 P1 OPEN，关联CONV03-GPT-01：重复Manifest条目实际pass=true/errors=[]；重复摘要条目替代应覆盖成员实际pass=true/errors=[]。同时缺少父归档时17/17仍总PASS，归入完整性根因，非另增ID。预期拒绝重复/遗漏及非完整测试集，保留原有效不变性能力。
- CONV04-GPT-02 P1 OPEN，关联CONV03-GPT-02/R1Z-GPT-04：15mA输入与任意改成20mA的limit得到PASS；未绑定任意测点/时窗字符串得到PASS；10**1000触发OverflowError。预期现行10mA不能由调用者覆盖、输入绑定批准证据与工况、非法/越界输入结构化拒绝。现行历史失败仍保留，研究验证器非生产安全放行。
- CONV04-GPT-03 P1 OPEN，关联CONV03-GPT-03：非整数映射1.9被截断，实际VERIFIED_SAFE_MATING；只有GND/DET两端、缺中间接触序列，仍VERIFIED_SAFE_MATING。预期严格类型/唯一完整映射、真实双侧端到端证据及完整顺序，未知保持UNKNOWN。
- CONV04-GPT-04 P1 OPEN：空规则集实际PASS_SYNTHETIC_CHECK；强制规则缺状态仍PASS_SYNTHETIC_CHECK。预期依据独立固定必需规则清单和显式状态闭合，缺失/非法/未知不能通过；仅合成验证。
- CONV04-GPT-05 P1 OPEN：原SYSTEM_ICD.json声明J_FPC_R2 p12=GND、p25未分配；中央实际读取固定PCB1 Blob cc85d8f231caffcf8fc77f240ef3c4381471e574，p12无net，p25=GND。p1/2/3为CAM_PCLK/VSYNC/HREF，p10=PRIVACY_LED_SENSE。原文件不改，后续候选全引脚逐项回读并纠正。五项P1为隔离研究风险；如用于安全生产放行可能P0，禁止部署。旧CONV03三项不全面关闭。
## 3. 技术成果及边界
SC-01～04草案接收，不批准分离阈值。按电芯端≤3.20V、持续限流且无其他能源的条件，四/双支路功率严格小于128/64mW，与历史模型334.5984/205.785mW比较仅为条件矛盾；非A0实体功耗。保留TB6每支路绝对峰值严格<10mA及16/16 FAIL，M09 FAIL/T02 OPEN/D08-B未冻。原生PCB1/2回读U7/U22 RB/LB 27k VSET、15k ISET；U8/U23 RR/LR 24k/19.1k；四ISET网络仅芯片与电阻，低电流补偿问题待原厂适用性/实体确认。PACK142仅2+2匹配，PACK149 1+3冲突待决；SOA/DCIR/PCM/NTC缺证。PCB2/3 Blob 4b9fa2617576c4371237c44a9699523b06524c46 / 5c1229831b08d19bab4e262dec9dfa7efde3292d，原生J_POGO_L/R均1x8 0.70mm、p5 DET p7/8 GND；RFQ2x4 1.27mm recessed contact7；中间FPC、双侧镜像、配对、公差和顺序未证，不等同不兼容或可直连。U1六个未分配非SPI物理pad不是六个已合法GPIO，须核原厂；摄像完整数据/时钟/电源/控制、可辨识采集状态与独立硬件关断缺证，不实现采集。四电流两侧汇总观测矩阵秩2，仅在抽象拓扑假设成立，不能代替四支路真实安全证据。PCB-K静态方法限定接收，不生产接入、不运行第三方软件，效能未证。
原工程记录中的原始本地日志、原厂完整资料及实际宿主准入未全面独立证实；无新增SPICE、原生CAD重建或实体带电测试。WBS38/100、正式2/11=18.18%、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED；不增减。DEC-188接收有效成果、DEC-189登记五项OPEN，下一阶段合同按DEC-190制定；未获专项权限保持HOLD。