# HALO-INT02-DIGITAL-ENGINEERING-01｜DEC-195～197正式阶段级执行合同
OWNER_AUTHORIZED / DESIGN_QUALIFIED / CONDITIONAL_T0 / DISPATCH_READY。项目日期2026-12-14 UTC+8。负责人明确批准统一主候选、阶段级自主原理图/PCB候选布局布线/SPICE/机械CAD/BOM联合设计及整改回归。继承DEC-01～197、HALO-STAGE-RD-001、HK-01～06、PROMPT-QA V2.0及V1安全否决。下一中央决策DEC-198。唯一00 MASTER Codex，实际提交尚未确认。
## 0. 唯一工程空间及精确权限
repo https://github.com/yfei7131-source/aiar-，唯一工程分支 agent/master-r5-r6-r3，固定父 44335f47532618ae3ec6d2f1f2b09656720e0c93 / Tree 84103786ba02473ab178a04e7a71d479ce65b278，唯一长期主研发候选根 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/，实际完整树确认不存在。DEC-196在该根内授权新建并连续修改原生原理图/PCB/工程库、网表、实际SPICE模型与波形、机械CAD、ICD/FACT/BOM及测试；含候选全板布局布线的必要工程设计和普通非强制Git候选提交/推送。历史正式原理图/PCB/库、旧工程目录、正式生产FW、main、05/04分支及其他目录一律只读。禁止强推、重置/清理用户工程、PR合并、制造输出及生产部署。候选布线与正式生产布线明确分离，formal_routing_authorized=false不变，SNAP-1未过。只在已批准接口与约束、可核实源及适用门禁内实施；未裁定架构、未知网或安全关键边界不得擅自选型、改判据或作为生产签认，停止受影响实现并保留真实部分结果。旧DEC-194草案中禁止候选布线/只局部摆放的范围由DEC-196明确替换；其余技术细节及更严格安全/产品/生产边界继承。不得将此解释为正式ECO或生产放行。
建立唯一主线，OD367为研究起点，PP363保留已批准比较数据；不擅自最终选型、增加新活跃架构或同时建第二套主工程。一次按需导入必要工程资产，原生路径和相对库链接在主根内闭合；固定历史对象可引用不复制。不为各组或各轮复制整个工程。仿真/局部比较采用同版参数及最小临时工作，不能把互斥候选混进同一BOM；检查点可回滚而不改历史。
## 1. 固定输入
中央前置 a8871830a0295694ddad0be297a879d4a3d58944 / Tree 0a42194d727db429ac25c3a4a4c3cfda104e18f7。冻结入口必须实际读取本正式文件和同次新增规范 research/GOVERNANCE/RD-REFORM-V1/HALO_UNIFIED_ENGINEERING_CANDIDATE_V1.0.md，由下发入口提供实际中央Commit/Tree及本合同Blob。
- 前置完整技术草案（仅技术及验收细节，旧授权/待决段不作为执行许可）：https://github.com/yfei7131-source/aiar-/blob/a8871830a0295694ddad0be297a879d4a3d58944/research/INT-02/CR01-R5-R6-R3/HALO-INT02-DIGITAL-ENGINEERING-01/DIGITAL_ENGINEERING_CONTRACT_DRAFT.md Blob 413964685ea051c0488b577851fdc9d783793b91
- DEC192/193中央验收及七根因：https://github.com/yfei7131-source/aiar-/blob/a8871830a0295694ddad0be297a879d4a3d58944/research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/CENTRAL_REVIEW_DEC192_193.md Blob 2b5281e94213bc1620dd45652eee6cba4fca45de
- 阶段规范：https://github.com/yfei7131-source/aiar-/blob/a8871830a0295694ddad0be297a879d4a3d58944/research/GOVERNANCE/RD-REFORM-V1/HALO_STAGE_DRIVEN_RD_V1.0.md Blob 860b07468168fe72cdc58b7d3021db15e277c949；WBS 32cd8f6694ea3dfe0cd87172c4df9befa0a1718d；上一正式合同14411c4560a2215748acd109bd100fd9de36fdf4。
- 工程固定输入 https://github.com/yfei7131-source/aiar-/tree/44335f47532618ae3ec6d2f1f2b09656720e0c93/engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01 。草案19项文件及其它11项中央/工程/SCM必要Blob共30/30实际匹配；原53成员及既有回归证据不改。05固定6413ffaf2c5bbd38785ba6894979b796e631a1f4 / Tree 406d6aea15d4c6e8edbe8bd4edffc7f9aca50219只读，草案RFQ/原厂证据两文件固定。历史FACT/BOM/HW按草案精确路径及Blob；其他源从T0/SOURCE_INDEX取得原固定引用，不消费动态HEAD。
- 旧原生ECAD源根 https://github.com/yfei7131-source/aiar-/tree/44335f47532618ae3ec6d2f1f2b09656720e0c93/engineering/master_r5_r6_r3/eco_staging_candidate，下列49个文件为固定树实际枚举（不是新工程测试通过）。仅导入实际所需文件；原工程不写，忽略.prl等用户配置，重新校验相对库引用、必要3D资产与所用符号；缺依赖不得默认为工具可用。
- footprints/HALO_R6R3_REAL.pretty/ANT_2450AT18A100E_3216_IPC.kicad_mod 055ebeedd6fe7b00f91745ef19a133db4a243891
- footprints/HALO_R6R3_REAL.pretty/CAP_1206I_T527_IPC.kicad_mod 253f369b80f1a8ac860ba727df71920b079be4ad
- footprints/HALO_R6R3_REAL.pretty/DF40C_10P_0P4V_HIROSE_IPC.kicad_mod 78b9a8cd137f9d5279cf832732d7bc66aea5f523
- footprints/HALO_R6R3_REAL.pretty/DSBGA9_BQ27427YZFR_IPC.kicad_mod d10028d332fbea4d76e356d8a705cf325af19627
- footprints/HALO_R6R3_REAL.pretty/FH35C_25S_0P3SHW_HIROSE_IPC.kicad_mod cb25172dcc74937ec82aa7399d3df3406aff3a8a
- footprints/HALO_R6R3_REAL.pretty/LGA14_BMI270_BOSCH_IPC.kicad_mod f260be1935bd135e51112198944d98a9eb9d348c
- footprints/HALO_R6R3_REAL.pretty/LGA7_DMM4026_B_I2S_IPC.kicad_mod 318c0915441314566fe2a49a6117350846d8fe3c
- footprints/HALO_R6R3_REAL.pretty/NPTH_ACOUSTIC_0P90MM.kicad_mod 6b284d211faa25feffd88d6de5f8530b104aa873
- footprints/HALO_R6R3_REAL.pretty/PASSIVE_0201_0603M_IPC.kicad_mod fed45cd0882682dc1715a7a84cc68272f21ef4da
- footprints/HALO_R6R3_REAL.pretty/PASSIVE_0402_1005M_IPC.kicad_mod 2fbc23f4db14b569a5f4f9ec6c029973eb079ecd
- footprints/HALO_R6R3_REAL.pretty/POGO_8P_QR_FLEX_IPC.kicad_mod 414157e440e9fa64882af17688a40b0be19e35a0
- footprints/HALO_R6R3_REAL.pretty/QFN56_ESP32S3_EPAD_IPC.kicad_mod 59d20571bd667b9887ddc8fb7506f08e36c75d02
- footprints/HALO_R6R3_REAL.pretty/SC70_5_MCP6566_IPC.kicad_mod b2908d3f54c66e10f52bf58f42cad92badd5c8f0
- footprints/HALO_R6R3_REAL.pretty/SC70_6_IPC.kicad_mod 77550c4bcf1dc584d6c2f3db368fed4851afd107
- footprints/HALO_R6R3_REAL.pretty/SOD923_VMN2M_ROHM_IPC.kicad_mod d431f1a3249c90f8c90ff31a003b29f750ccf0d7
- footprints/HALO_R6R3_REAL.pretty/SOT23_3_IPC.kicad_mod eae636e1e0c533834b13417f820aa76a9803c8a8
- footprints/HALO_R6R3_REAL.pretty/SOT23_6_USBLC6_IPC.kicad_mod 76a64c17979330c1c82ea0f4e04d45adbcf228c2
- footprints/HALO_R6R3_REAL.pretty/SOT323_SC70_3_NTS4101P_IPC.kicad_mod 400bcf88f0e1f7fbb652c1aea882a774107f0ac9
- footprints/HALO_R6R3_REAL.pretty/SOT563_NST3946DXV6_IPC.kicad_mod ce56eafa591ed3c063ea9a4ba228cac61bacab68
- footprints/HALO_R6R3_REAL.pretty/SOT563_TPS62A01_DRL_IPC.kicad_mod 10afbb664f86643825ba690d2e7275af81c966e1
- footprints/HALO_R6R3_REAL.pretty/TESTPAD_SMD_0P60MM.kicad_mod e7521285474b3751dd86f82200b8fbbaf9e30cf3
- footprints/HALO_R6R3_REAL.pretty/TQFN16_MAX98357A_EPAD_IPC.kicad_mod 887a7a6d62f8e42dde606f58fc50971073a58350
- footprints/HALO_R6R3_REAL.pretty/UQFN16_TCA6408ARSV_IPC.kicad_mod 7ece5e5efb8930fcefe014f765519d759368eae6
- footprints/HALO_R6R3_REAL.pretty/USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod 2ee6a9083c56c7cb071ea6f6719a362040a40cd7
- footprints/HALO_R6R3_REAL.pretty/WSON6_BQ2970X_DSE_IPC.kicad_mod 1a6daa4838aa6190b013a6ce7a8249f1f99c2b5b
- footprints/HALO_R6R3_REAL.pretty/WSON6_CSD85301Q2_IPC.kicad_mod 039a8830a7a54ee41bdf901cef516cc348454cb8
- footprints/HALO_R6R3_REAL.pretty/WSON8_BQ25170DSGR_IPC.kicad_mod 662ff66cbdd7bb53e69d9e32cd1585a34f084150
- footprints/HALO_R6R3_REAL.pretty/WSON8_TLV9022DSGR_IPC.kicad_mod f659e98f1be4b7338c5c329d1264e6e65bbb9e28
- footprints/HALO_R6R3_REAL.pretty/X2QFN12_TUSB320LAI_IPC.kicad_mod 47d4b4f93e649002620abb5bcf8341a96fe3107b
- footprints/HALO_R6R3_REAL.pretty/X2SON4_LP5907_DQN_IPC.kicad_mod 5cf9fe9aa33dc75e944d4b577715ed87f2e29d35
- footprints/HALO_R6R3_REAL.pretty/XTAL_2016_4P_CCW_IPC.kicad_mod 0464ed61cb896889d313343f72e74051bc77c304
- kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_dru 7bfe7e0e7d5c8c46fd84cb6c886f1b901e9c4d26
- kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb cc85d8f231caffcf8fc77f240ef3c4381471e574
- kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pro d9706352435cf2959b1ca995c7569f83c4a1fc75
- kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_sch 8581bd25909d1dbe4db20ae76a375f7ba0548791
- kicad_project/PCB1_Right_Main_r6r3_eco_staging.net 76637eab87935805b00589af7c86c309a5430f20
- kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_dru 8a920cccb3fec15051df9b87be95cde942b11a4e
- kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb 4b9fa2617576c4371237c44a9699523b06524c46
- kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pro d757b7af96359bfbf1738a3c69f2b8680246966c
- kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch 125891c3aeb3ec4782ccf3920ce95fa79433826d
- kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.net ae328ba354807b4ba90ef1b0b2312f042d796bac
- kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_dru 8935a4c1a844bb3aeb7bfebda097bd921452fbfd
- kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb 5c1229831b08d19bab4e262dec9dfa7efde3292d
- kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pro acf5b96595dffd0530abaa3bcdca6f43d4aeff3b
- kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch b732184257d11b8782efafb3b05b407803d60b28
- kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.net 91fa0d0cee1a9557ff29bb50553743c3a2f6bb04
- kicad_project/fp-lib-table 5526e33465e87cfc7d15df8de9883b88ebf96464
- kicad_project/sym-lib-table 813818a14b09c7d8eb52f01b9af4d12dff227cad
- symbols/HALO_IC01.kicad_sym 572e1db260d91c64edec04b834dba77d6962117d
- 历史机械只读源 agent/me-02 固定7889353b38a07405ac89578a6fae5d43aa3c576d / Tree 340de60218311db7309977e715d576e78cd094d7。本次中央实际读取R1X/R1Z SIGNOFF并枚举原生FCStd，尚未实际打开CAD二进制。只按需使用其模型及证据，不改变04 WAIT_PIN或恢复角色，不假设旧363/359与统一367/363同版；须核对实际几何、实体ID及当前原生板。精确输入：https://github.com/yfei7131-source/aiar-/tree/7889353b38a07405ac89578a6fae5d43aa3c576d/engineering/me/ 及 https://github.com/yfei7131-source/aiar-/tree/7889353b38a07405ac89578a6fae5d43aa3c576d/mechanical/cad/ 。
- mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd 22a7247d0145ca627cc74a9566b95f9120cabc50
- engineering/me/ic01_r1x/HALO_R1X_K2_OD_363_Isolated.FCStd e3e73d68fbd9890b15809aa4975d886f06e1b917
- engineering/me/ic01_r1x/HALO_R1X_K2_OD_363_Isolated.step 39b6b741aacd39d03f33212a66fa1bb2916f5aba
- engineering/me/ic01_r1x/SIGNOFF.json 85e69bb9926c8009f3ab525e4770286427838214
- engineering/me/ic01_r1x/X1_K2_SPACE_AND_DFM_EVIDENCE.json 969ceb75d1bfff1097810adc3643bd8386aa2128
- engineering/me/ic01_r1z/SIGNOFF.json 6ea32ae42c84a4c494fe286046e6216223dd58b5
- engineering/me/ic01_r1z/Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json 08ef4e34e9f397d9215341ee809d435f21eed507
- engineering/me/ic01_r1z/Z0_SAME_VERSION_ENTITY_AND_PACKAGE_LEDGER.csv 1e4a4a3e0c181a2458462ba025b2929314d40b08
- engineering/me/ic01_r1z/FIXED_INPUT_INDEX.json 4ff3713b58479a7ac89cfa2d8eb4a6dfbb4dca42
若实际打开失败、历史模型不可用、LFS缺失或同版不符，停止依赖其的几何签认；可用已证实的固定参数完成独立研究，不凭空补尺寸或重新复制多套CAD。
## 2. 实际T0、阶段内执行及验收
T0一次增量准入。核对正式合同/新增规范、固定父树/唯一新根不存在或可核实同任务检查点、合法干净无冲突工作区、必要原生资产、实际模型及RAM/磁盘/工具/许可/可得额度、原生工具实际version/help与必要最小验证。KiCad主平台、ngspice、FreeCAD仅使用既有合法可用环境；不安装/提权/外传/增加费用、不自动调用外部软件或云服务。未知遥测记UNKNOWN；工具或必要源缺失仅阻断相应操作，固定父或写权限不符不写不push；实际具备后直接执行，不单开预检窗口。已提交不重发。
D0：按DG-RC01～07完成架构决策差量与需求约束矩阵，分批准要求、候选、事实和UNKNOWN。比较供电/降载、摄像资源及成熟替代接口等在真实功耗、热、体积、成本、功能、隐私、制造和风险的取舍；保留原四电池及架构。重大变更（主控、供电拓扑、冻结接口、TB6解释、D08-B、电芯、结构冻结值）提交明确最小决策，不预选为正式设计。SC-01～04草案独立记录，当前TB6每支路绝对峰值严格<10mA不变，历史16/16 FAIL保留。可先行独立合法普通整改，不因一个重大问题冻结整个包。
E1：围绕DG-RC01/02/05实际修订主候选原理图、必要网表/符号与SPICE关联；检查四路充电、2+2槽、U10/U25保护身份矛盾、BQ25170低电流ISET、低过驱比较器、反灌/异步热插拔、四支路观测、降载及电芯保护协调。依据可追溯原厂模型/数据，运行获准新SPICE及适用边界/容差/温度/SOC/老化/故障组合，保留原始波形、真实版本/命令/rc/误差、极值及失败/不收敛；缺关键保证/实际负载只能条件敏感性或BLOCKED，不捏造模型和阈值，不以模型代替实体SOA/PCM/NTC等安全放行。候选设计必须可编辑、与网表和FACT/BOM绑定；未裁定参数保留明确待决，不把错误身份直接替换为最终选型。
I1：Pogo/FPC、摄像和主控资源，端到端配对四段及左右镜像、原生引脚、完整时钟/数据/供电控制、带宽与GPIO合法性、PSRAM/绑带条件、接触顺序与公差、故障及独立隐私关断候选。摄像需合法知情、明确可辨识的采集状态及撤销、默认禁止采集；不实现采集、自动启动、隐藏活动或绕过指示。缺签认配对、模组图、资源和安全证据时不强行完成未知连接，不宣称实物功能。重大主控/接口/架构变化另行裁定。
P1：同一主候选原理图、三板PCB、候选封装库和机械CAD联动。优先U1、四CSD85301Q2、四BQ25170 EP、U19、尾接口、实际已证实的属性/封装/几何冲突。按同版原厂图纸及公差纠正，允许实际候选布局、普通通孔及布线；基于批准电路接口、可核实叠层/间距/电流与安全约束，先完成证据齐备的网和功能区域，再做同版联合回归。对未知安全网、未批准架构或缺必要规则的网标BLOCKED，不盲目填线或以减网、伪短接、清除既有走线、篡改规则/豁免获得好看的DRC；只有必要且有差分/理由/回归的候选局部改线。禁止修改正式原板、扩大冻结板框、未批准POFV/HDI，禁止正式Gerber/钻孔/生产输出。核实原生保存回读、全网表/器件/完整引脚网络、ERC/DRC、连通性、走线/过孔与物理叠层，区分候选与历史338/86/0/815/189并记录真实变化。机械使用固定可编辑源并实际CAD回读，按同版UID及几何、装配公差、FPC/声孔、皮温和重量验证；保留原0.040mm反例及适用0.050mm判据、M09/T02/G26，缺板厂数据/关键XYZ不能声称可制造。热/实体重量未知不升级。产物为真实可编辑三板原生源及关联库、机械源与适用研究STEP、工程差分与原始日志，不以报告替代。
F1：共同FACT/BOM/ICD差量、必要原厂资料/版本/页码/条件/保证或典型/哈希，现有OD/PP成本基线及同版数量/税运/制造估算；未签认报价实际现金UNKNOWN，不扣虚构库存或重复240耗材150预备。必要RFQ审核稿，禁止RFQ发送及对外披露/采购付款；缺证停受影响范围。
V：以唯一主候选版本核对电路、SPICE、PCB、机械、BOM、ICD及成本完整一致。必须实际做原生持久化读回、必要适用ERC/DRC/网表/几何、解析或仿真交叉验证及关键失败控制，禁止缺测PASS。已接收73项研究测试只在受影响范围回归；42/786仍为窗口报告，相关改动需真实验证；不得为统计数量重复历史82项或整轮CONVERGENCE-01。保留38门禁及历史失败，形成真实INT02_EXIT_ASSESSMENT和下一裁定清单，不自签SNAP-1/FINAL/INT-03。
依赖T0→D0；E1/I1/P1在固定输入、已准入区域内并进，P1仅消费同版已核实电路与接口；F1贯穿，V集中。单窗口按实际资源分批，普通问题自主整改，不强制串行、不人为限制任务数。每根因有可证伪判据；无新证据停止无效重复，连续两次实质不同修复仍失败暂停对应根因并记载；重大裁定按需报告。工作检查点保存真实状态/恢复位置，不生成重复全套资产。
## 3. 不变门禁、交付及验收
WBS38/100、正式2/11=18.18%、联合REWORK_SCOPED、38门禁6限定PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED；M09 FAIL/T02 OPEN/D08-B未冻、TB6严格<10mA及历史16/16 FAIL、G26≤41℃、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN/NOT FOR FAB、formal_routing_authorized=false、RFQ WAIT_SEND 0/5、S0～S5 PLAN_ONLY；OD367/PP363既有研究范围、01隔离/02与03 HOLD/04 WAIT_PIN/05无新任务/06只读/INFRA BLOCKED、EDA v3.2.7生产边界、PERF-00 CONDITIONAL/0/7及100×未证。四电池、独立充电、双快拆、USB-C、眉框FPC、后头围、靠耳麦、冻结外观、合法隐私、01005下限、普通通孔优先、≤50g硬/<40g优化、A0无显示、最终双目AR光学6～8g、2000现金硬/1500目标全部保持。重大架构、冻结值、安全、费用、权限、正式生产设计、RFQ外发、采购、制造、实体带电、生产部署、正式放行及晋升另批。不得恢复角色或新增费用。
阶段台账含任务ID、依赖、输入、版本、对象差量、验收、真实PASS/FAIL/BLOCKED/NOT_RUN、检查点；原始可编辑原理图/PCB/库/网表/SPICE/CAD/同版FACT/BOM/ICD、决策与安全需求差量、真实工具日志/波形/测试、成本/门禁矩阵、剩余根因、复现与HANDOFF/SIGNOFF/MANIFEST/SHA256SUMS，按实际适用整合。唯一候选根含主版本索引、源文件映射及禁止制造标识；缺产物明确阻塞而非空报告或假工程。实际资源/Token/费用/主动时间/等待/返工缺失记UNKNOWN，效率不可证不宣称。工程提交仅授权目录、普通非强制推进固定父（同任务检查点连续提交允许，最终差分从原父检查），实际回读远端父/Commit/Tree/Compare及文件，失败LOCAL_ONLY/BLOCKED，保护历史和工作区。集中封存内包 HALO_INT02_DIGITAL_ENGINEERING_01_ENGINEERING.zip 与独立同名.sha256；唯一外层 HALO_INT02_DIGITAL_ENGINEERING_01_DELIVERY.zip 三成员含DELIVERY_RECEIPT.json，绑定实际版本、范围、内包字节数/摘要及测试状态。Manifest排除自身和SUMS、SUMS排除自身；严格安全路径、唯一覆盖、CRC及独立摘要实际复算，回执不自嵌最终Git/外包摘要。用户只上传外包，输出真实路径、大小及状态。中央独立验收后才可正式关闭缺陷、增减WBS、晋升。
## 4. PROMPT-QA V2.0正式设计复评
DEC194草案未量化评分，不能编造历史分；本次初稿设计评估92/100（24/14/18/20/16），两项P1设计问题：旧草案只局部摆放与新候选布线授权冲突、原生机械及库来源不完整/重复副本风险。已定向修订：明确DEC196仅候选布线与正式门禁分离；唯一长期根、一次导入、49原生ECAD文件索引、9机械只读资产与同版核查、固定30必要Blob实际匹配；不为凑分重复优化。最终设计96/100=25/15/20/20/16，扣4分为实际模型、工具/权限及资源等未证，非测试实测或成功率。P0文本否决0，无未关闭影响派发的设计P1。实际T0条件独立，未知不判PASS。正式入口锁由实际远端回读确认。
01 PASS阶段级任务消除重复副本；02 PASS不重做CONVERGENCE；03 PASS受影响回归；04 PASS取消旧限制冲突；05 PASS一次T0；06 PASS候选/正式与安全判据明确；07 PASS真实固定链接；08 PASS固定30对象、49原生索引及9机械对象，正式入口回读绑定；09 PASS原生可编辑输入输出；10 PASS UNKNOWN保留；11 PASS唯一00/中央独立验收；12 PASS唯一根及历史保护；13 PASS独立已准入任务继续；14 PASS依赖及关键门禁；15 PASS单窗口实际分批；16 PASS原始测试与物理证据分离；17 PASS全部门禁；18 PASS DEC195～197精确授权及禁区；19 PASS检查点/限定停止/回滚；20 PASS真实工程复现；21 PASS按需固定引用；22 PASS物理/边界条件；23 PASS阶段分解不设无效任务限额；24 PASS关键路径与未裁定阻断；25 UNVERIFIED实际模型；26 UNVERIFIED实际工具/权限/许可；27 UNVERIFIED实际资源/额度；28 PASS三成员双层交付；29 PASS授权目录正常提交及实际回读；30 PASS真实反馈。27设计PASS/3 UNVERIFIED；设计96≥95，实际T0满足后直接开展本合同获准任务。未实际启动、未创建主候选、未修改工程、未实施测试；实际提交0/1。