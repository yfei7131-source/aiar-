# HALO-INT02-CONVERGENCE-01｜中央限定验收与技术根因集中登记
DEC-192、193，负责人明确批准；项目日期2026-12-14 UTC+8。归档PASS、技术REWORK_SCOPED，阶段INT-02不晋升。中央父d4685a3cfa43650ed197d48c686c12bdbbcae3e1 / Tree c3769d4c9b5cdf69f47e8cd8bfa6a8c51b409aaf。
## 1. 工程事实及独立验收边界
原DEC-191合同 Blob 14411c4560a2215748acd109bd100fd9de36fdf4。收到 HALO_INT02_CONVERGENCE_01_DELIVERY.zip（182674 bytes），内包164873 bytes、SHA256 2bcc944a92b4f2575b12fa9e6f99a777e26447a505913ac9c876f763f7a1f042；本次重新实际读取原用户包，外层CRC3/3、内层CRC53/53、Manifest51/51完整唯一覆盖、SUMS52/52完整覆盖、独立摘要一致。回执记录正式合同、内包及Git身份。继承此前中央原始字节与远端Blob 53/53一致、固定输入52/52、中央实跑18原测试+55新增控制=73/73 PASS（含9个既有反例及46附加控制）、隔离恢复前两轮32成员及缺父归档控制实际rc3/17 PASS/1 NOT_RUN；未将本次重新阅读计成新增测试。原生75个FPC引脚与固定接口表一致，R2 p12无网/p25 GND。此次重新读固定树、差分与关键源；工程父14478d6e5f73535b280206c7b9297110ed45e1ca→44335f47532618ae3ec6d2f1f2b09656720e0c93 / Tree 84103786ba02473ab178a04e7a71d479ce65b278，ahead1/behind0，53新增全部engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01/、0越权。05固定6413ffaf2c5bbd38785ba6894979b796e631a1f4 / Tree 406d6aea15d4c6e8edbe8bd4edffc7f9aca50219只读。53个固定文件见下列索引，不另行复制历史归档。原用户二进制未上传GitHub。
- COST_EVIDENCE_DELTA.json c11737efe840073ffb349d9acbe65cee4de0f6d8
- DIGITAL_FEASIBILITY.json a389d0b3ecd9b3d8ad43cce8bed6711a767ea60c
- FACT_DELTA.json aa1a64379c219b5e8e228fbf30f7576fdbbcd508
- GATE_PRESERVATION_MATRIX.json fc043e3ff2ab0f69d2d78c047af78b84a43a43bf
- HANDOFF.md 9873b01e52c2c8598aafee005cb3d4709eb7a256
- INTERFACE_BUDGET.json 934611137e622a6d22a8556d0e71f1c9f44a0084
- JOINT_VALIDATION.json a4a94b1510e85a2b88659bc1813b76ea6e70024b
- MANIFEST.json f36c04468cd38492532279dfa914b70f22da2beb
- MISSING_PARENT_CONTROL.json b8ce769158cac0f25f52108d6cb335d48e985e52
- NATIVE_READBACK.json 9ecf970db0ffc7835962a4c4dae91ca90b54171c
- PUBLIC_READS.json a4b9babe8507c77e673fc667377e52cd8552799f
- REMAINING_ROOT_CAUSES.json 8d48231475a790229eb3199e8982cb0c7492ad7d
- REPRODUCE.md 305e4567ce8e56d91331093236479ec5df30407b
- RUN_A12.json 4b8b33ffc3525b7e8b824afb450828a4db594e25
- RUN_A34.json 0187907d538df5bcda4e0ea7d05cba3b6bbe17d3
- RUN_A5.json 7496afde90dbf01ae310cbc1c8929eeedd732849
- RUN_BCD.json 150e3ddff38e0502a0c1e7f86913b32e3306a3d4
- RUN_DEP.json d6f3be2e07496acfff827196848dd1d1da747974
- RUN_F1.json 67ca4285b2b85a8e57921fc2506680ed96b22657
- RUN_LEDGER.json 0e04fa84f6e7a0fce35662901556fee20eda3c91
- RUN_PAGES.json 49ddcec37ebd9ca28d03ab1761a581bb5d7c3683
- RUN_PUB.json ff81d8de7a92e6662888043ed5cf3859639e7b85
- RUN_S1.json f6b65271b92a8738108e6413e0c4909ba4c6fcc5
- RUN_S2.json 51a7a18fa1afe1d0ec9ac211e1ab3b1a3007582b
- RUN_TRACE.json 27ad8a25f3953a9d44e8d2a598e2f587853d55c2
- RUN_V.json af5c9fc946c6ddb04b2721fe6dbcb4974084a787
- RUN_VIS.json 27967fda673cf2b3c522530997119686d3d59daa
- SAFETY_AND_INTERFACE_DELTA.json f15f859db79ffe4f9816e21e477a1b293a06266d
- SHA256SUMS.txt 989dc000a7ca74af878d7a9e5ee750ef3b90a6ba
- SIGNOFF.json 7ac7f22f252b65e0685d5f63ca2de0d3c60de71b
- SOURCE_INDEX.json 350a45ac9d4a4326fa63d639f907ef7af60a2d21
- STAGE_TASK_LEDGER.json b8457333acfe0135fac895323b5a74461c5cbe11
- T0.json d9ef7c87c2def62cb399b84943fe81265e582b9e
- VALIDATION_RESULTS.json 3ac30564e710355a68b4a1857623e352281b7697
- cost.py 518613851a285b41e6873f293f91aa2da97b9ada
- digital.py f3086d1abb9127f5ea51b2fe3fc9690a69dca8fd
- facts.py e17c45df86a00d4c16810cb331d3da02f2f1b1d2
- guards.py 450235c4d663bf0a3d518920e506f3bc1a11477f
- interfaces.py 6d8e3c8c58037a574d82522da6b0fa502329472f
- ledger.py 8adc1a6e75647225a6874dc37743aac9d3dc0849
- native.py 20b11a7e9cff87c005ef9c586cdec770fb54e18f
- pages.py c546077d8d58422a3253afbaee07882a4409fe07
- public_reads.py 384b327217f160600ea6c47cd14ac621f74a8374
- read_pdf.ps1 b9b78306bba7021db221ab300cb3ff4cf208636a
- regression.py 2765ff60f1021af231ab6c1e4481acdd3aebb013
- review_pages.py 7affa11099d136a9354854ce3af06a4442669065
- safety.py 4dfd385e143f5efd48d6ec7d41e867b894e07903
- seal.py f4fc47b29bfa371f0eed31c9ba1b741cf9d503d2
- stage.py ce34fc6b2391c0fe1440fe048c9d1eb762234c0f
- t0.py 388a8f194f46555f4f24ba2ae051422cc91646c4
- trace.py a3e61465b01a1c31d91dad6f617f132251d92c70
- validate_stage.py 872624c35c10a1f798f29c46919628c690c63688
- verify_delivery.py 17677e9e2ae04034bd24ec368dd8485850b78e6d
12组在T0后已开展，绝非12组技术通过。A1历史FAIL/待证；A2/A4/C1/D1/F1 BLOCKED；A3/A5/B1 WAIT_EVIDENCE；V REWORK_SCOPED。原执行记录的42项联合局部检查及786项异网引脚交换反例未完整中央重跑；不计入中央73，不自动签认。未做新SPICE、原生CAD实施及实体试验。原STAGE_TASK_LEDGER.json中的19935.723秒（含中断至检查点）是执行窗口报告，不是全流程实际工时；主动工时、Token、成本、等待、返工及效率倍率UNKNOWN。
## 2. DEC-192限定关闭
CONV04-GPT-01 CLOSED_SCOPED：仅本轮研究候选已验证的清单完整唯一覆盖、重复拒绝、缺依赖非通过、隔离不变性；非生产归档准入。
CONV04-GPT-02 CLOSED_SCOPED：仅已验证固定TB6阈值、输入类型/证据语义与异常控制；不关闭TB6物理FAIL或改变阈值，不签认实际测量。
CONV04-GPT-03 CLOSED_SCOPED：仅已验证完整整数映射、合成双侧及顺序拒绝规则；实物Pogo配对、时序、公差仍UNKNOWN。
CONV04-GPT-04 CLOSED_SCOPED：仅已验证必需规则清单/状态失效关闭；非生产EDA认证。
CONV04-GPT-05 CLOSED_SCOPED：仅J_FPC_R2错误引脚记录纠正及已核实原生映射；不把摄像数据通路或FPC实体连通判为通过。保留原历史缺陷、原件和失败，不追溯全面关闭CONV03或其他缺陷，不修改生产QA。停止重复已接收候选验证器研究，只有真实新反例或受影响变化触发必要回归。
## 3. DEC-193集中技术根因登记（分组索引，不另造重复正式缺陷ID）
DG-RC01（P0安全风险，FAIL_HISTORY/WAIT_EVIDENCE）：TB6现行四支路绝对峰值严格<10mA、16/16 FAIL，R1Z-GPT-04及M09/T02/D08-B保持；SC-01～04草案未经批准。持续限制的条件性功率不足、侧汇总矩阵rank2无法唯一观测四支路、真实A0服务负载和硬件快速降载边界缺证。需求裁定须有原始追溯、故障工况、测点/方向/时窗及不确定度；分离阈值只是候选，绝不取代现行安全判据。低过驱比较器、DCIR/SOA、有效电容及实际工作温度待证。关联现有根因，不新立重复编号。
DG-RC02（P0安全风险，BLOCKED）：固定原生PCB1 U10/PCB2 U25 Value=BQ29703DSER、MPN=BQ29700DSER；RR/LR为4.35V槽。此前中央原厂参数核查支持保护协调风险；实际装配身份及原厂电芯极限未知，不选定替代或宣称安全。四个BQ25170设定电流低于50mA，ISET补偿网络、PCM/NTC/温度/保护时延需原厂确认；PACK142为2+2研究优先非冻结，PACK149 1+3与2+2冲突，不批准换槽。关联历史安全与充电问题，需候选电路/解析及条件模型，实测另批。
DG-RC03（P1，安全接口未通过，WAIT_EVIDENCE）：Pogo PCB2/3板端1x8/0.70mm p5 DET、p7/8 GND vs RFQ 2x4/1.27mm凹陷7，FPC四段、双侧镜像、接触顺序、寿命、受力倾斜及防汗未签；右尾J_TAIL_3 Value插座与MPN插头冲突（工程记录）。现有编号不能推断物理配对。继承热插拔失败；安全放行需实体证据，不能以合成验证器替代。
DG-RC04（P0功能与隐私阻塞，BLOCKED）：DVP 8位数据至少8GPIO，而现有乐观上界5（含3个未经批准绑带脚），无绑带待审仅2，p28涉封装内PSRAM；原生无网不是可合法分配GPIO。摄像模组精确MPN、供电/电平/时钟/控制/带宽未证；独立硬件默认关断、明确知情可辨识采集状态、撤销和故障锁止仍缺。比较合法主控重分配、成熟串行接口/桥或替代架构，保持冻结外观但不得为隐蔽性牺牲告知与指示；禁止实现采集或规避隐私保护，重大架构变更待裁定。
DG-RC05（P1，关键安全身份涉P0，WAIT_EVIDENCE）：FACT_DELTA报告34 UID/68同版差量链接、19属性疑点、322组焊盘网多重集；原730条账本不修改，既有U38/U39/U40_G12及R_SHED_V1/V2五组未统一；U19旧表六处差异、尾接口、多个Value/MPN矛盾。逐项统一符号/封装/网表/BOM/模型/采购，候选变更保留唯一复合键及可追溯来源，不作全量重复筛查。原19疑点为报告数量，不等同19新增正式缺陷。
DG-RC06（P1，涉及热安全的放行风险保持，BLOCKED）：工程局部筛查12741对矩形庭院、53对<0.05mm（包括重叠），TH_SKIN_R两侧0.040mm；U1裸露焊盘与原厂图差异、四CSD85301Q2几何差异、四BQ25170 EP无过孔；并非原生DRC/板厂DFM。两候选各273贴装位缺完整XYZ上限，机械包络、板间/FPC公差、热路径未闭；39.1037/39.1024g模型非实体。APG历史反例、M09 FAIL/T02 OPEN/G26≤41℃保持。按真实受影响封装、局部空间、同版壳体和合法普通通孔工艺开展隔离整改，未签认不得出正式制造文件或扩板。
DG-RC07（P1，BLOCKED）：OD367/PP363条件历史成本2636.89/2660.19元不是报价，实际应付UNKNOWN，RFQ0/5；两方案243板级分组为报告口径，未确认217料号/221位置每候选、采购量价、MOQ、板厂/装配工艺与运费税费待证。2000硬门禁/1500目标，240耗材150预备各一次，剩余可支付预算1610/1110；保持不发RFQ、不下单付款。与DG-RC02/03/05/06共用事实，避免重复询证。
以上七组登记是既有及新证据的集中根因索引，不把候选报告异常自动新增为相同的正式缺陷或关闭原ID；历史全部缺陷有效，P0/P1为技术攻关优先级。所有专业原件、必要签认、重大裁定和生产权限继续按原门禁。
## 4. 结论
接收有效研究成果，限定关闭CONV04-GPT-01～05，保留原38门禁6/29/1/1/1，WBS38/100，正式2/11=18.18%，REWORK_SCOPED，SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。正式PCB338/86/0/815/189；不新增WBS权重，未形成正式制造基线。DEC-194下一工作包编制，不等同隔离工程实施授权；无新增工程窗口。