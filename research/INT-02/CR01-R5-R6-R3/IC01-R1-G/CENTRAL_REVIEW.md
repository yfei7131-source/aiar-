# IC01-R1-G 中央联合工程验收｜2026-12-07

中央裁定 REWORK / OWNER_DECISIONS_PENDING。五窗口交付齐套，保留限定成果；SNAP-1 BLOCKED，FINAL未生成，NOT FROZEN / NOT FOR FAB。AR40%、A0 75%、2/11=18.2%、历史82/100不变（不重新打分）；38正式门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED不变，19历史QA专项14 PASS/3 REWORK/2 BLOCKED不与新增缺陷混计。D01–09、D09-W01、DEC-01–04及D08-B待审批约束继承。下一轮尚未下发。

## 中央实际证据
5/5 ZIP，179文件；CRC5/5、主清单169/169（各包排除MANIFEST及SHA256SUMS自身）、SHA256SUMS174/174；无重复/穿越/符号链接路径。外部sha256未收到。原始ZIP仅登记真实SHA256，二进制未上传main。
本次实际Python QA交付一致性5/5、SCM unittest40/40（45/45）；在上轮原始R1-F FW ZIP解包生产C源码，以gcc -std=c11 -Wall -Wextra -Werror -Wpedantic -O2 -Iinclude 编译本轮QA反例程序及src非app C源码，6/6反例全部复现（不计作功能PASS）。battery_mgr.c SHA256 9dd051352235010ede3a0b2ece05ffa8d55eca49ff691495d0f4ccfa8e367c5b、fw_app.c bbb12935e1886e39daee82bfabb6f75062bb0ba3cc52426bf19fae17d24a0411，与QA固定输入报告一致。SCM内嵌同版BOM SHA256 d2123419594908f53322e69ee1e93220b75679a53184fc3b2e20c4eac32d0aaa匹配输入锁。ME独立复算42行8%裕量最大舍入误差0.000048g，DELTA_ITEM合计0.0077g。
EDA独立导入实际v3.2.3 halo_trust_core.py，在临时隔离账本做3项探针：有效已消费账本 is_replayed=True；损坏JSON=False；未知schema空列表=False。发现R1G-EDA-LEDGER-01（见下）。不计为完整生产路径验证。当前无KiCad/pcbnew/ngspice/FreeCAD，未复跑完整EDA原生矩阵、Windows NTFS/WSL DrvFs、宿主部署或物理样机。供应商网页价格未独立实时核实。
GitHub实际远端16分支、14 PR OPEN；5个交付分支各ahead1/behind0，72变更路径（QA7/ME9/SCM15/EDA33/INFRA8），所列变更路径落在各自写域。中央本地Git Blob SHA-1对照远端树34/34（QA7、ME9、SCM5、EDA5、INFRA8），非全部179文件验证。主基线416883f0c920d648fd0afc3ff4f391437473041a，冻结PROMPT-QA V1.0未改变。

## 当前候选版本
00 MASTER agent/master-r5-r6-r3 32aa4c89694ee1cde41ece02cd264523a6ecfe06 PR14 暂停；01 QA agent/qa-02 3d1cf2ff1334ef8740366ea6d895a715c7082e5d PR11；02 FW agent/fw-02 329b4a60ae3851d9345cb4744887153e38ed91ac PR12 暂停待新任务；03 SW agent/sw-02 6b7d4934c4ec42394aa3d0737991bcefb84baadf PR10 暂停；04 ME agent/me-02 79fe8d93ffc64ab32f90aedfb08dce5acf35b82e PR9；05 SCM agent/scm-02 77eab5842f4807211f9f505b57e771554f22ac5c PR8；06 EDA agent/eda-03 9e3c45cac33f0661b2951a46cb6cab52d669a067 PR13；INFRA agent/infra-r1f dd1b01071df9e600a7c5b3b7774a1f2934a8af89，无PR。

## QA/硬件：REWORK
QA原生报告确认R1F-HW-CMRR-01：3.100784V反例未排除，基准线性调整率角3.049667..3.101076V；54dB压力3.046585..3.104145V；50dB压力3.043028..3.107745V；高增益60dB模型3.047966..3.100598V。压力角非原厂保证插值，不能以典型曲线豁免。REF3312启动滞后/毛刺及有限增益模型误差待修，3.12V恢复报告PASS。保持Vfall>3.05V、Vrise<=3.10V、0–60C保证条件，M09 2.330011V FAIL、T02 OPEN、F03最差3.007363V模型边界、100mW PASS/120mW FAIL、D08-B未批。
QA报告12/12铜对象白名单技术验证PASS：3孤立via+9 stub必须原子处理；仅删3 via负例新增7段悬空。隔离副本PCB1警告106->104、未连442->442，PCB2警告85->81、未连315->313，非白名单零漂移。正式仍338封装/95段/3孔/817未连/195警告，0 DRC规则错误及0 ERC为历史原生报告。隔离预期86段/0孔/815未连/189警告不能冒充正式状态。DEC-06实际删除二次审批未获；白名单固定32aa4c89对象哈希，新ECO冲突时需重审。原dog-bone禁止，XTAL_P历史未经授权删除保留事实。

## FW：REWORK
中央复现六反例：CE-FW-01旧OCVTAKEN使旧50% SOC被标MEASURED；02大幅充电后持续STALE；03异步SOFT_RESET反复触发；04无界重试；05 IRQ应急未持久化；06低压掉电被旧REC_CLEARED掩盖。对应R1G-FW-OCV-01/02、PERSIST-01及DOC-01（TRM版本与硬件接口滞后）。6/6反例非功能通过，保留历史25/25已测范围。真实RTC/NVS、完整ESP-IDF镜像及物理t0–t5仍BLOCKED/NOT_RUN。建议02定向修复且以新反例验证，禁止在ISR直接阻塞写Flash；硬件接口变化需00固定签认。

## ME：CONDITIONAL
窗口FreeCAD 1.1.3报告9 ECO、0/82器件结构、0/740器件间碰撞，最坏链7/8，RSS8/8；U19/APG_R B.Cu基准WC -0.055mm软接触，F.Cu WC+0.025mm、刚性外壳WC+0.110mm、RSS+0.128mm；C_FG_VDD_R迁移关闭模型级原FPC问题。新增质量0.0077g（中央复算），PACK142 A0 W0净37.2406g/裕40.2198g、W1净36.1230g/裕39.0128g；A1 7g光学含固定件W0 40.6935g、W1 39.4865g（均含8%）。方案互斥、非称重；SCM BOM质量40.243g与ME配置口径不得直接混用。建议00/04仅解决U19最坏公差及绝缘压缩可靠性，不重复全量机械设计。

## SCM：CONDITIONAL
同版69行BOM nominal MOQ 3398.91元、含LR01–03采购优化及新ECO现金3039.64元，中央上次3036.94暂估差2.70元。六项无MPN变更数量优化3005.68；采用MASTER BOM所列Yageo RT0402替代候选2999.29（余量0.71元；43.9%工程估算、0%正式报价），未纳入未来整改ECO，不冻结成本。REF3312价格上行风险需持续计入储备核验；旧16颗精密分压电阻供应缺口R1G-SCM-01未关，不能将1%替代直接视为电气等价。QTY5 1574.49元/套为独立批量估算。CD-ECO-02仍待审批、03拒绝、240耗材完整保留、80不扣。RFQ0/5发送/报价，5 WAIT_SEND。不得采购、付款。中央实际40/40测试。SCM包额外携带历史R6-R2 ZIP供历史测试使用，未将重复归档视为新增成果；后续限定交付差异，必要fixture固定引用，避免重复传输。

## EDA：REWORK（v3.2.3候选保留）
窗口报告三项M04缺口及模板漂移候选整改，新增目标类别/路径签名绑定、命名空间、两类QA凭证、模板、审计；6套40/40为窗口原生记录。新版本Stage1独立QA未通过，生产信任链另待批准。
中央新增R1G-EDA-LEDGER-01（P0候选安全阻塞）：halo_trust_core.py ReplayLedger._read_entries 对JSON解析异常或结构异常返回空列表，未严格校验schema；实际在临时账本验证有效已消费记录is_replayed=True，损坏JSON及未知schema空账本均False。此为底层探针，不宣称完整生产绕过已实证；但损坏/未知状态不能等价未消费。必须fail closed、保持原始证据、严格旧schema迁移及持久连续性；结合独立检查点验证回滚/缺失、并发及事务消费原子性。禁止直接清空账本。先修复候选，再独立QA，避免重复全量验收。
生产01_QA信任链尚未获批。候选建议独立qa_trust_root.json，仅01_QA离线公钥、域隔离；备选统一v3角色根。建议负责人批准独立根方向，不授权生成/读取私钥、安装公钥或部署。平台准入必须绑定具体执行器代码摘要与受控测试证据，而非仅版本标签；待独立QA核查。Stage2–7 BLOCKED，formal_routing_authorized=false。

## INFRA：方案交付限定通过，部署BLOCKED
报告Win11 Pro 15.73GB物理内存/0.83GB可用、Hyper-V未启用、现有WSL同宿主权限问题保持。独立原生Linux闲置主机优先（可用性未知）；独立VPS预算仅窗口估算30–80元/月，云控制面进入TCB；本机Hyper-V条件备选需独立管理权、资源及计划重启。现有WSL内部加固不能隔离不可信宿主管理员。方案中的root只追加检查点需与执行器fail-closed核验契合，不能用记录存在替代强制保护。本轮无实际部署授权与证据，离线钥匙、公钥OOB、独立管理员、宿主选型及新EDA独立验收均未关闭。禁止上线/付费/重启或生成生产钥匙。

## 下一轮建议（未授权、未下发）
建议00针对电源完整误差、启动毛刺、真实器件供应及U19公差定向整改；02针对六反例与文档/接口定向修复；06针对账本fail-closed及待批准QA信任链最小整改。01/04/05在新固定候选就绪后增量独立签认；INFRA等待宿主选择、独立QA及公钥核验，不重复方案研究。负责人分别批准12对象原子清理（固定白名单）、独立QA信任根方向、宿主路线/预算与下一轮整改。保持D08-B及CD-ECO-02未批，不合并PR、不冻结、不投板，不提前正式布线。

## 原始ZIP SHA256
ZYD_HALO_IC01_R1_G_01_QA.zip 7002543678777f573725f21edf1b69c775f499261d5eea4920fb0fd31cc8c19e
ZYD_HALO_IC01_R1_G_04_ME.zip cc4700a07fa39cf936c62e7579f9794a5d226ac76612d2b6595198ccda35070a
ZYD_HALO_IC01_R1_G_05_SCM.zip 857c08c6f34c584803c583cb31028ec65a0215c8eae9285eb50e3b755c4bc2f2
ZYD_HALO_IC01_R1_G_06_EDA.zip 4a8999abf0ea82f768415c5f1356b105375a3bfdd9ff54997147517abe7e5655
ZYD_HALO_IC01_R1_G_INFRA.zip 9c96e1d5ff8e72d583f1e371df2d12874400c81ee1bd5bb1df55d4ab6134f2e7
