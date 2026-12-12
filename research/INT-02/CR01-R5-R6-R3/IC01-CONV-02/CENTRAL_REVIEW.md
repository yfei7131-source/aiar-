# ARCH-01｜中央限定验收及DEC-173～178批准（2026-12-12 UTC+8）
OWNER_APPROVED / ARCHIVE_PASS / JOINT_REWORK_SCOPED。负责人明确批准DEC-173～178，累计178，下一DEC-179。中央原基线83baa4157eb2c09a72e2a367e8540275b40b68e3，实际工程1b78cec742ff84356350b0ecdfce3bf2640a2064，父08ec3b7b9fc9417b6ee7d754c1715c036daec95d，Tree d9da3406d9e8da376d2cf8fc38cf238a8919fd45；SCM固定6413ffaf2c5bbd38785ba6894979b796e631a1f4。单窗口交付1/1、远端1/1，25授权新增/0越权。正式提示词实际执行由工程证据支持，手动提交动作未单独确认。
## DEC-173 限定接收
外层 ZYD_HALO_CONV_02_ARCH_00_DELIVERY.zip SHA256 662d77d386de528548ae6611f708ce192f9d1439be31873f6de54ef5bb037de9；内层 SHA256 5ff9138fa05493fcaaeb80e063e9f4582b503e0e93d765ec2dd8835779589574。中央本次重新读取原件并核验CRC2/2、独立SHA、Manifest24/24、SUMS25/25；内层26文件含运输回执。远端固定父与25授权新增一致。先前中央验收已报告25文件Blob核对及81交付输入哈希一致。接收14功能行、12物理块、86关联UID、8比较行及6项PLAN_ONLY验证计划；不把规划当执行、文档筛查当安全证据或模型当实测。原厂全部原件、独立SPICE/KiCad及实体仍未全面复验。约25.23分钟为执行方部分计时，不证明全周期或提效倍数。WBS38/100、正式2/11=18.18%不变。
## DEC-174 校验器限定关闭
依据先前中央验收报告82/82候选测试（16历史、3中央、2对称、57工程边界、4额外中央）及3个旧校验器错误通过行为复现，限定关闭CONV01-GPT-FACT-01 P1；固定候选https://github.com/yfei7131-source/aiar-/blob/1b78cec742ff84356350b0ecdfce3bf2640a2064/engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/validate_fact_ledger_candidate.py Blob ad113823063d9bf5e7b00ced2d42859c1efb9b37。交付自测为78/78，与中央额外4项分开。此次批准同步未再次完整重跑82项，不把先前报告冒充新复验；不自动替换原生产或历史工具，不关闭其他缺陷。
## DEC-175 TB6根因研究授权
保留每支路绝对峰值严格<10mA，历史16/16失败；固定最大正向1742.94mA/反向2.817775mA为不同支路统计模型，非物理电芯实测。若全部电池端持续供电同测点、无其他持续能源且端电压≤3.2V，四/双电池功率严格<128/64mW；历史端功率参考334.5984/205.785/205.696mW。仅条件必要性，不证明原始需求错误；原热插拔测点、时窗、方向、审批链、正常供电和电芯SOA待查。旧失败及M09/T02保留，不重跑仿真或自行改门限。
## DEC-176 接口与充电收敛授权
RB/LB 4.20V、RR/LR 4.35V的固定槽位策略；PACK-142数量匹配不等于电芯身份/安装安全确认，PACK-149标称满充需1普通+3高压，与现有2+2不同；禁止改充电设置或批准选型。原固定Pogo板端DET=5/GND=7，RFQ触点7缩进的物理配对方向、厂家编号、容差及接触先后仍未证；不是已证错误。CAM_HREF/PCLK/VSYNC仅时序名，数据、XCLK、别名/桥接、独立隐私联锁与关断证据待查；不宣布摄像无法工作，也不增加隐蔽采集功能。四支路不可由两侧汇总电流唯一确定。集中追溯，不改生产电路。
## DEC-177 候选保护
OD367/PP363仍唯一活跃研究候选；峰值准入/功能分段与同侧双通道集成WAIT_EVIDENCE；双基座及板合并仅WAIT_APPROVAL概念。淘汰范围严格为BQ25120A单片直接统管四节及ESP32-S3-MINI-1直接平贴7.8mm板；保留ESP32-S3裸芯片、成熟局部PMIC/高集成/SiP资料级机会及原生EDA能力，不以两条淘汰路线否决整个成熟技术类别。无新证据不重复筛查，未批准新活跃候选或正式替代。六项MVP PLAN_ONLY，S0为带电强制前置。
## DEC-178 集中执行与治理
新研究步骤IC01-CONV-03 / REQ-CONV-01（管理编号，不晋升阶段）。唯一00 Codex研究合同research/INT-02/CR01-R5-R6-R3/IC01-CONV-03/REQ_CONV_01_CONTRACT_AND_PROMPT_QA.md；原研究目录新增子目录engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/req_conv_01/，旧工程文件只读。全部历史冻结、38门禁6/29/1/1/1、正式PCB338/86/0/815/189、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN/NOT FOR FAB、formal_routing_authorized=false、电源WAIT_EVIDENCE、RFQ WAIT_SEND、实际现金UNKNOWN保持；不允许新电源仿真、生产ECO/布线/固件修改、采购付款、制造、部署、实体带电、RFQ发送、PR合并及阶段晋升。
