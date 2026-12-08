# IC01-R1-N 中央限定验收及DEC-44～50批准记录
2026-12-09 UTC+8；负责人已明确批准全部七项。REWORK / SCOPED_RESULTS_RETAINED。00 CONDITIONAL，01 REWORK_SCOPED。AR40%、A0 75%、正式2/11=18.2%、历史82/100、38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED不变。
## 工程版本与证据
00 agent/master-r5-r6-r3 4fae4ff93d30f750f60f489edc867d873f464d8c SIGNOFF Blob 0e515d200f8d564e4f88502b865de7e1b6419b6a；01 agent/qa-02 aa49b3759d5e4f5985be80006675805235f751ff SIGNOFF Blob 441c0e33b948a9e46c23df74a1601604c2496752；06 374018b7bfbea621a95bfebc5d33f70ca6fcb2b9 SIGNOFF Blob 1a3aed3c74c74a0af0d2c6c454a4946035298ca1。前轮中央记录：215文件、CRC2/2、顶层MANIFEST/内部SHA256各211/211、MASTER嵌套125/125、选定新工程Blob9/9、06运行时10/10；外部摘要0/2。MASTER断言、QA6/6、15供电波形及慢跌落波形复算、PROOF01～03及EDGE01/02底层复验为上一轮中央记录，不冒充本次原生重跑。当前实际重新计算原始ZIP SHA256：00 2485618e690bb27e566e9a19b1af66065d4cee5fb8196bdeef5c1876213c50d5；01 8ce7c4d9b18a940cc2ae98bcd93049d86d15e1e1536de42d78ac927a4ee68d09；非外部独立摘要。原始ZIP未上传。未独立原生重跑ngspice、七KiCad CLI、Windows NTFS或实物；厂家原资料未独立核验。
## 结果与缺陷
固定Route A 100mW 3.108496V / 35.614mA晚期，Route B 80mW 3.110990V / 32.734mA；520ms实际驻留（30～550ms）、5us全驻留细步；A120/180、B100/120/180失败，M09历史FAIL保留。N02-C1四支路3.169mW vs M02-B2 8.373mW（3.8V四电池同模型），24mV/us 150ns 10.9173mA；50mV/us 40ns 5.9138mA、80ns 14.9661mA、150ns 27.0179mA；N01默认80ns，不能拼接40ns通过。N03 U41慢跌落100us/1ms/5ms约0.0293V，指定工况限定收口，不等于全容差或实体。A/B隔离候选新增41/37封装（PCB1 27/23、PCB2 14/14），估算+0.055/+0.030g，R1-L 196封装饱和属于占位研究，非正式PCB。正式338封装/86走线/0孔/815未连/189警告。R1-L Lab3281.45/AXI3359.15元，零换料候选3160.90/3238.60元，RFQ0/5，预算未通过。
R1N-GPT-HW-01 P1：功率账本缺理想参考源、完整电池端与储能，残差0不足以证明闭合。R1N-GPT-QA-01 P1：离线验证入口 all(v.get("pass",True)) 误将未执行计为通过，中央缺pcbnew且指纹不符仍rc0；不等同底层EDA fail-open。R1N-GPT-QA-02 P2：EDGE-01账本哈希采样于恢复后的有效事务，报告与字段不一致；即时取样原账本未变。EDGE-01 P2、EDGE-02 INFO保留，Stage1方向获准但实际未激活；原始36/38、QA副本38/38语义分列，Stage2～7/Windows生产/INFRA BLOCKED。01本轮被测为固定R1-M，非R1-N。R1M-GPT-HW-02批准模型限定关闭；HW-03批准指定慢跌落模型工况限定收口；HW-01/04/05仍有剩余，R1-L六项正式关闭仍0/6；TPD-01、POR、CMRR、DET/SOA、T02、M09及历史缺陷继承，不重复登记同一超限根因。
## 批准决策
DEC-44 接收00及01有效增量，联合REWORK、进度不变。
DEC-45 登记R1N-GPT-HW-01、QA-01/02；HW-02模型限定关闭及HW-03指定慢跌落工况限定收口，其他门禁继承。
DEC-46 授权00低过驱传播延迟、50mV/us反灌、U40保证上限、完整能量账本及器件数量最小优化，80/100mW双候选。
DEC-47 授权01固定R1-N独立电气验证及修复离线入口状态汇总、EDGE-01采样时点，不改06源码。
DEC-48 授权04/05固定Route A/B新增封装、空间、热、引脚、BOM增量研究；禁止正式改板、采购。
DEC-49 授权02固定Route B 80mW最低功能57/20/3mW预算只读研究；禁止正式FW修改及功耗策略/35ms接口冻结。
DEC-50 批准中央管理同步及PROMPT-QA V1.0任务下发，ZIP及外部SHA256。
## 约束
D01～09/D09-W01及DEC-01～50继承；四电池/USB-C/FPC/独立充电/快拆/后头围接口/靠耳麦克风/隐蔽摄像头不变；≤50g/<40g优化、光学6～8g、A0≤3000元目标2000；01005下限、禁008004、普通通孔优先、POFV另批、不提前HDI；KiCad9.0.9主平台、嘉立创仅辅助、Allegro未批。D08-B未冻、SNAP-1 BLOCKED、FINAL未生成、formal_routing_authorized=false、NOT FROZEN / NOT FOR FAB。禁止正式ECO/布线/扩板/冻结/采购付款/制造/生产部署/生产密钥及真实账本/合并工程PR/INT-03/豁免。未选择事项待批。
