# IC01-R1-M 中央限定验收及负责人批准记录
2026-12-08 UTC+8。REWORK / SCOPED_RESULTS_RETAINED / OWNER_AUTHORIZED DEC-37..43。
## 固定版本
main 入场 2add9b8ae8ad9d21874b2af5fef9df8ce88ca131；00 933497ba0889f18acfa2218e6972ef8284c436fc；01 470596aae272e0e285464fc4db987b8e3be90009；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9；04 3a33999549dc636de5f0bb83446d18856c6ac020；05 91e7002316ba14df88d6ef40b8f2a89a1e5cabc6。本轮同步前实际回读上述HEAD及00 SIGNOFF 736c9242ff56e65234acb905bd5a36d94fa8a824；01 SIGNOFF c44c881ed353fe29c5bd22db02583262980b0a09及06 SIGNOFF 1a3aed3c74c74a0af0d2c6c454a4946035298ca1 为前轮回读记录。
## 中央验收记录（继承前轮，不冒充本次重新测试）
两ZIP 118文件，CRC2/2，MANIFEST及内部SHA各114/114，选定远端增量Blob12/12，固定06 SIGNOFF匹配；外部摘要0/2，原始ZIP未上传。前轮记录本地ZIP SHA256：00 a6eed86ed25996a39fd38dacb0c3872a1d133a11ed63d1d49f512b604b28a6cf；01 ce988e84b6fffbe63439d7b598c53769e6b5e2529ffb9b78108ac34607f359bc。MASTER交付断言及QA一致性6/6为前轮测试记录，非底层安全复验。原生ngspice/KiCad/Windows/物理断电未中央复跑。
00 CONDITIONAL证据接收，正式关闭六历史缺陷0/6。M01 A2 100mW 3.140648V、105mW 3.137792V，120mW失败；B 80mW 3.143224V。总500ms非单电池500ms（约470ms）；细步长总100ms。38.1mA及264uF不提高。M02 B2 40/100/250mA静态振荡改善，80ns/24mV/us反向9.7857mA，192k/50mV/us 11.0321mA失败，189k未统一验证；新增约10.2mW静耗可能抵消M01节省约11.16mW，未联合建模。M03慢跌落100us/1ms/5ms危险释放约2.675/2.810/2.810V；POR估算非厂家保证。M01/M02/M03不得拼接单项PASS。不得冻结D08-B。
01 QA限定证据接收：PROOF-01..04窗口PASS_SCOPED，原始36/38，QA副本38/38语义；七CLI、Windows隔离为窗口报告，中央未复跑。Stage1仅方向批准，实际激活未授权；Stage2..7、Windows生产、真实账本/生产密钥及部署BLOCKED。真实物理断电NOT_RUN。
## 新增登记（负责人批准）
R1M-GPT-HW-01 P0 联合模型缺失及静耗冲突；02 P1 仿真总时长与单电池驻留时长不符；03 P0 慢跌落危险释放；04 P1 POR保证范围无证据；05 P1 189k/192k参数不统一。R1M-QA-EDGE-01 P2待复核（回滚状态误标），EDGE-02 INFO（恢复字段差异）。全历史缺陷继承，不关闭旧六项电源缺陷。
## DEC-37..43
DEC-37 批准双窗口限定验收及REWORK，维持进度。
DEC-38 登记上述7项，继承历史缺陷门禁。
DEC-39 保留M01-A2 100mW与M01-B 80mW双候选联合验证，M03限定保留，M02-B2比较基线；不冻结D08-B、不放宽TB6、不扩板、不豁免预算。
DEC-40 接收固定v3.2.7 QA证据，批准Stage1隔离POSIX/WSL2方向；实际激活待中央剩余核查，禁止生产。
DEC-41 00联合M01/M02/M03模型、低静耗防倒灌与慢跌落专项，原门禁和失败证据保留。
DEC-42 01 EDA剩余补证、固定R1-M电源独立增量复验；02/04/05按固定候选与影响触发，06只读、03暂停、INFRA BLOCKED。
DEC-43 批准中央记录与任务计划同步GitHub，PROMPT-QA V1.0审核，自动ZIP及外部SHA256；不合并工程PR。未选择事项待批。
## 继承门禁
AR40%、A0 75%、正式2/11=18.2%、历史82/100；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。D01..09/D09-W01、DEC-01..36继续有效；D08-B未批、T02 OPEN、M09 FAIL、CMRR/实体DET/SOA BLOCKED、DEC-11未选、SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB、formal_routing_authorized=false。四电池与原产品接口不变，≤50g/<40g优化、光学6–8g、A0≤3000元目标2000元；01005下限、禁008004、普通通孔优先、POFV另批、不提前HDI。KiCad9.0.9主平台，嘉立创CLI仅辅助候选，Allegro未批。禁止正式ECO/布线/冻结/采购/制造/生产部署/真实账本/生产密钥/合并工程PR/INT-03。
下一轮命名IC01-R1-N；当前同步仅管理文档，不修改工程。
