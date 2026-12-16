# EA05 中央限定验收与 DEC-224～230
2026-12-16 UTC+8。负责人对七项建议回复“好的”，按原建议范围登记。继承DEC-01～223及全部历史门禁。中央父 52dd2dde0b19baac66ec28715720fe39999b46e4，工程父44a69ae37d09c5a8512bfa30e4f98a6ac0e00056。
## DEC-224 限定接收
OD367-EA05-r1 执行与交付实证1/1，不倒填人工提交动作。技术FAIL / REWORK_SCOPED。执行器20项矩阵2 PASS_SCOPED、9 FAIL、4 PARTIAL、2 CONDITIONAL、3 BLOCKED。保留全部失败证据。未中央重跑ngspice、FreeCAD，未实测。
中央KiCad 10.0.8复跑三板DRC 32/18/3，未连441/311/60，ERC 11/11/3，与EA04持平。53项DRC含3库差异、14丝印覆铜、36丝印重叠。中央复算62组完整波形1476423点，四路峰值62/62与记录一致，6组越限，另1截停。56组采样低于限制不等于整机通过。
## DEC-225 同步证据
EA04接收ce5/EA04_ARCHIVE_RECEIPT.json执行器完整验证回执（5项85016009字节），保留中央与执行器证据层级。EA05载荷5ed1694b093dbe451155bb068fcb51e57d786f9a / Tree 2916177bf737689075c9fe40b73c265c1ef4d12c，归档 f4533de796385dcfd591ed77f1a08099da2b5856 / Tree f1c4065e25c5a95671e9fa6397d403eab9433e2e。225/225变更Blob匹配。双层CRC通过，内包357成员、353原件、清单355/355、摘要356/356。两包本地Git Blob与远端一致，远端独立摘要吻合。中央远端双ZIP全字节直读仍PARTIAL，后续只补证据，不重传。
- DELIVERY SHA256 0dc84b2ab504bcd18f686407d1c6a1e159067d9e54c98272b0fe0204b360c6f3
- ENGINEERING SHA256 0c41ab66518335abbb75393efbbbe0a86e9684d6802502248647aa39dceefb4d
## DEC-226 登记问题，均OPEN，关联既有根因
|中央跟踪号|关联|事实及复核要求|
|---|---|---|
|EA05-CEN-01|RC01|bypass两步长11.03154/11.03213mA，20pF为假设，复核寄生边界与断能|
|EA05-CEN-02|RC02|gear约10.048mA，skipweld约4.6105A，区分数值误差、默认状态及预充故障。三对波形不作六个根因|
|EA05-CEN-03|RC03/04|执行器报告原配对0/84、32768B超时及隐私双粘63个不安全组合，需逐项复验|
|EA05-CEN-04|RC05/06|跨版本端点对805/812相同。PCB1差6对、PCB2差1对，各网络计数一致，先核铜岛、焊盘UUID与配对算法，再判定真实变化|
## DEC-227 原理图整改
ERC_REVIEW.csv列出25个power_pin_not_driven，来自ce5/drivers.csv，按板和网络关联ce5/edges.csv。逐项核真实源、回流、上电顺序、符号引脚及失效状态。证据充分再按既有授权整改并做同版前后复验，不用虚假驱动或豁免。当前25项均OPEN。
## DEC-228～229 未连分级与候选布线研究
ROUTING_SCREEN.csv以board和source_row回指ce5/edges.csv，行单位为报告端点对。234个板级网络共812项。driver_ERC、lib、space分别335、11、56，合并去重370。余442仅未命中这三个标签。identity、legacy、interface为原表附加线索。pair_diff以两端UUID无序对与中央复跑比较。
中央保守初筛规则（可复核，非新增硬门禁）：C暂缓735项，含ERC域或风险网名；B待核77项，含局部问题或证据不足；A已证条件完备0项。risk_name按网名前缀ADC_、BAT_、BQ_、CAM_、CMP_、CSA_、DET_、DRAIN_、ERR_、FB_、FG_、GATE_、G_、HP_、HW_、ISET_、NTC_、N_、OP_OUT_、PRIVACY_、PROT_、SW_、TUSB_、V、WET_、1V8、3V3、GND筛查。网名只提示复核优先级，不能证明安全冲突。B类逐网核电气定义、器件身份、接口、空间、回流和约束，C类先查架构及安全依赖。证据完备才提名A类。所有行route_authorized=NO。仅研究候选授权范围、差量回归与回退，实际改铜或布线须另批。
## DEC-230 资源建议
原理图及PCB 45%、电源25%、机械15%、主控接口10%、BOM及交付5%。动态调整，保留完整安全验证。下一轮合同与PROMPT-QA须另行完成，未派发。下一DEC-231。
