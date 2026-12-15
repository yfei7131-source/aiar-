# ZYD HALO | EA03 中央限定验收与 DEC-211～216
2026-12-15 UTC+8，负责人正式批准。中央父 7fd0329aaa6c49d67d46f4995939fd0ad1fb61ed，工程父 2f1e24fe75e1498344050406b4d4bcc8aa5da42a，载荷 d68294cef33367b0f5b70dd40dbf2ab860353329 / Tree 9a9f4240b9a1e5258b5fe76d3d7f3a1c3cf8bfd7，归档 3cc79dc911df03c196988e2709d4dc5c9f2a99a5 / Tree 6861f3174f6ffa1b4b2684c9ab264bb06187d366。OD367-EA03-r1。

## DEC-211 工程成果限定接收
交付1/1，实际执行有证据，人工提交动作未独立确认。外层3成员，内层303，原件299，302/302清单摘要通过。213/213变更按版本索引比对Git Blob一致（workspace-ignore.txt映射ce3/.gitignore）。本地内外包与远端Blob一致，复算外置摘要文本Blob也匹配。
- HALO_INT02_ENERGY_ARCH_03_DELIVERY.zip SHA256 264546f2d8f1d6e861f3456c111fb62d59d71919e109d667175b5a5c7f859463，Blob 4df5efa2a6d1c040d160c51d6e43abf6ebfe4925
- HALO_INT02_ENERGY_ARCH_03_ENGINEERING.zip 78746210字节，SHA256 8bd55fa85910dc8dda64efcec750fd3b26f7fc006731bae6b0b012c54090b4f4，Blob a17a089ed534aa80643f7185d732d66b7a027685
- 中央视角严格归档 PARTIAL。未直接回读远端双ZIP全部字节复算SHA256或取得包外完整回执。保留已验证部分，不重传。同步与技术验收独立。

中央KiCad 10.0.8重跑，板1/2/3分别DRC 32/19/3、未连441/311/60、ERC 10/9/2。54项含丝印重叠36、丝印覆铜14、库不匹配4。812未连另计，21项均power_pin_not_driven。禁止用标记、豁免或删除实体消项。
独立恢复ce3/native原始波形，逐点取四支路电芯电流绝对值最大值（mA）。contact 163.071、cold 181.273、warm 122.015、warmfine 107.918、reverse 114.705、halfstep 115.661、stuck 78.540、smooth 59.650、smoothfine 59.650、shortgate 239.079。10/10完整轨迹均FAIL。balanced.partial 550µs截断不计完整。保留历史16/16及DG01/CE02同8项失败，不重复计算根因。中央未重跑ngspice及FreeCAD内核，未验证实体或全部原厂保证。
## DEC-212 RC限定接收
四路native.lib名义47kΩ × 4.7nF = 220.9µs，历史4.7kΩ × 470pF = 2.209µs。仅接收模型参数一致性整改，保留OD料号冲突、容差、动态响应和保护风险，RC常数不能证明关断时间。
## DEC-213～216 授权
- DEC-213 研究双侧快拆暂停业务、独立安全监控保活。ce3/modes.csv双基座3.7V端功率上界73.77354mW，监听代理88.74817mW，缺口14.97463mW。乐观79.45211仍超限，睡眠8.98104仅满足功率必要条件。无实测，不冻结最低服务。
- DEC-214 四路独立供电和充电保护数字攻关。复位10mA边界、低流全温保证、PCM身份及独立温感仍需核实。
- DEC-215 固定主控、摄像、Pogo与机械联合整改。执行器报告缺3条指派、配对0/84、5°干涉1.491mm³、217未知料号及0有效报价均为待复核线索。
- DEC-216 批准唯一00 MASTER阶段级EA04，按同目录合同及审核执行。继承DEC-01～210和全部门禁。七组根因0完全关闭，INT-02 REWORK_SCOPED，WBS38/100，正式2/11。下一DEC-217。未选事项保持待批。
