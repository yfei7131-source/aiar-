# IC01-R1-P 中央限定验收与负责人批准记录
2026-12-09 UTC+8。DEC-59～66全部明确批准。联合REWORK / SCOPED_RESULTS_RETAINED。AR40%、A0 75%、正式2/11=18.2%、历史82/100。38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。

## 证据及范围
本文件归档前轮中央验收记录，不声称本次批准同步重新执行历史测试。历史记录：五ZIP/292文件、CRC5/5、顶层MANIFEST282/282、内部SHA256 285/285、外部独立摘要0/5；SIGNOFF5/5。历史中央13份归档波形积分、380行BOM复算、QA 10/12及两个实际判定反例、SCM4/4、隔离FW补丁反向恢复与重应用、4份FCStd结构/290个BREP及STEP结构检查。中央未原生复跑ngspice/FreeCAD/KiCad/Windows NTFS或完整IDF及实体试验，未全量逐Blob核验。当前批准同步再次实际回读main、七窗口HEAD、五份SIGNOFF、关键固定输入及冻结PROMPT-QA。历史版本比较相对各自父基线ahead 1/1/1/2/1，behind 0，授权目录范围内107/79/19/22/18个变更文件。原始ZIP不上传。
- 00 https://github.com/yfei7131-source/aiar-/blob/13c8d364d962dbe37cff7a5887899bc1a93ff032/engineering/master_r5_r6_r3/ic01_r1p_closure/SIGNOFF.json (Blob 025e95fbabb8e1fcb495d54435b4fb0420aff6c9)
- 01 https://github.com/yfei7131-source/aiar-/blob/0a916174ff429af057d86a3bc305a58a90b847d8/engineering/qa/ic01_r1p/SIGNOFF.json (Blob cbe8df0d71e729ff048fa37fecdab453c72a5767)
- 02 https://github.com/yfei7131-source/aiar-/blob/be07d18d8ea89ed3f55f90fbb08a9d7c74c0ff42/firmware/docs/ic01_r1p/SIGNOFF.json (Blob 3d8d07be66fd4eb743687fabe94dc8f9f1332dc1)
- 04 https://github.com/yfei7131-source/aiar-/blob/5e464d9bf30d53208c065cbed02e17a57c80ba64/engineering/me/ic01_r1p/SIGNOFF.json (Blob f97f1cdc39168e05adae23c1ff61e1166e7e2cd9)
- 05 https://github.com/yfei7131-source/aiar-/blob/58846bb53439c8dd1ff2e5da5ebc911df644abe1/sourcing/ic01_r1p/SIGNOFF.json (Blob 292014ab7e5e9f505359b4976b56e0f1a632cc3d)
## 分窗口裁定
00 CONDITIONAL：P02-C2主动低关断，80ns/50mV/us三温最差2.4738mA；150ns 1.6395mA、600ns 9.6593mA模型。静耗Option1 TLV9022 2.5759mW、Option2 MCP6566 3.8528mW，R1-O 7.2136mW。相对R1-L 351封装隔离基线，Opt1 A+16(13/3)/B+12(9/3)，Opt2 A+18(14/4)/B+14(10/4)；与正式338封装分离。真实低过驱最大延迟仍BLOCKED。P04旧Buck负电流截断/自激根因及双向计量改善限定接收；A100/B80 520ms，5/2us Vmin 3.107607/3.110132V；中央归档波形残差A5/A2/B5/B2为0.08230/0.08214/0.08080/0.08221uJ（非全分辨率），窗口0.0007/0.0002/0.0015/0.0029uJ，区分精度。215mW双电池DET_L A最低3.01824V/B 1.055149V待独立核查，不判A正式通过。A120/180、B100/120/180、M09历史失败保留。新候选四组尚未独立验证。
01 REWORK_SCOPED：固定R1-O独立电气确认旧2us根因、低过驱阻塞；窗口七CLI拒绝原因及正控制7/7、Contract v3.0 12/12、WSL2/Windows隔离证据接收；中央10/12（pcbnew依赖/平台限制），整体PARTIAL RC2；中央重复七条CLI及错误故障路径输入均误PASS。原36/38与QA副本38/38分列，固定10模块/bundle不动。Stage1未激活，Stage2～7、Windows生产、INFRA BLOCKED，物理断电NOT_RUN。
02 CONDITIONAL：补丁往返核验原fw_app.c Blob 692817ccd7fe08f419eca0bf096740ee151defe9，生产源码只读；窗口原反例5/5、PF2 9/9、核心19/19、ESP32-S3 core ELF PASS，完整IDF/实体BLOCKED；历史R1F-T06:318、R1H-T04:333断言失败保留。3450mV/500mA/200ms等提案未冻结；供电来源切换计时和USB有效供电能力静态风险待实际复现；OTA旁路边界研究；S1/S3候选不冻结，RTC不等于完全掉电持久化。
04 REWORK：仅固定R1-O四组，Z2占用106.4/102.5/109.1/105.2%，Opt1真实MSOP敏感性114.2/110.4%。实际放置PCB1/2分别12/27+4/13、9/23+4/13、10/26+2/12、7/22+2/12，全部FAIL。U40 FPC及SPK_R冲突、二极管封装/拓扑、无效MPN、计数及双路共因问题保留。TR90 A0 39.1624～39.1875g；AR6/7/8g分别38.5561～38.5812/39.6361～39.6612/40.7161～40.7412g模型，不是实体称重。
05 CONDITIONAL：固定R1-O四组A1/B1/A2/B2基础Lab 3361.18/3363.88/3371.34/3374.04元；优化Lab3237.20/3239.90/3248.18/3250.88，优化AXI3314.90/3317.60/3325.88，预算均FAIL；Opt1无效MPN参考估算非可采购方案；删除71.11元互斥降本，原U40电容通过删件路线规避而非证明全球无货；RFQ发送/回复/有效报价0/5各自记录。240耗材保留。

## 缺陷及观察矩阵（累积，继承全部旧报告）
- R1P-GPT-QA-01 P1 OPEN：七CLI重复合同/权威固定摘要；实际反例。DEC-62登记。
- R1P-GPT-QA-02 P1 OPEN：错误故障路径未参与判定；实际反例。DEC-62登记。
- R1P-GPT-FW-01 P1待验证：供电来源切换、计时与USB有效功率；静态观察，不冒充实测。DEC-63登记。
- GAP-R1P-OTA-01 P1候选 OPEN：OTA写路径旁路；DEC-63登记及边界研究。
- R1P-GPT-HW-01 观察 P1建议：215mW双电池Route B低压回归；DEC-61授权独立复验，不预先正式关闭。
- R1P-ME-PKG-01 / SCM-MPN-01 同根因：旧MCP6567T-E/MF无效，旧Option1候选准入阻塞；R1-P替代待同版验证。
- R1P-ME-PKG-02 / SCM-DIODE-01 二极管精确后缀/拓扑/最大高度；R1P-ME-PKG-03 U40/FPC/扬声器冲突；ME计数/共因历史观察保留；DEC-64/65授权复核。
- R1P-SCM-BUDGET-01 继承R1O-SCM-BUDGET-01同根因，非新P0电气安全事故。
- R1N-GPT-HW-01 P04模型改善限定接收，独立闭环未完成；R1O-GPT-HW-01、R1L-HW-K03D-TPD-01低过驱仍BLOCKED；R1-L六项正式关闭0/6；GAP-R1O-02隔离补丁接收但生产不关闭；R1O-GPT-QA-01原拒绝原因整改有效，不扩大为Stage1通过。历史所有M09/T02/CMRR/DET/电芯/SOA及R1M/R1N/R1O/EDA/ME/SCM等门禁继承。

## 负责人批准（原意保持）
DEC-59 接收五窗口有效成果、REWORK、进度门禁不变。
DEC-60 固定13c8d364d962dbe37cff7a5887899bc1a93ff032作为独立输入，A100/B80主备四组，最终架构未冻结。
DEC-61 接收P04根因改善，授权01同版低过驱、静耗、能量、POR及215mW双电池回归独立验收；实体门禁不放宽。
DEC-62 登记QA-01/02，01隔离验证器唯一七CLI、权威摘要、故障路径；06只读，Stage1未激活。
DEC-63 接收02隔离补丁，登记供电稳定性/OTA问题，最小反例与OTA边界研究，S1/S3候选。
DEC-64 04仅固定R1-P四组原生FreeCAD放置、包络、碰撞、装配、热、重量；不扩板/不APG切口。
DEC-65 05同版精确MPN、厂家保证、单套现金复算；书面RFQ、3000元门禁不变。
DEC-66 同步本报告、缺陷矩阵、STATE及获准任务，01/02/04/05并行；00按缺陷触发（不自行改动），03暂停，06固定只读。未选择事项待批，后续决策从DEC-67开始先核查编号。
