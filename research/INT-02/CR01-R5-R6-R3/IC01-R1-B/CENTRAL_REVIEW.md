# IC01-R1-B 中央联合验收｜2026-12-05
裁定 REWORK；SNAP-1 BLOCKED；FINAL 未生成；NOT FROZEN / NOT FOR FAB。四窗口交付绑定 MASTER ab28e60；QA额外绑定 EDA 2f10094。远端四窗口HEAD匹配，14 PR OPEN。
## 证据边界
本次管理同步重新实际读取四原始ZIP，CRC 4/4，325文件，SHA256及预期Git blob见ARCHIVE_INDEX.json；原始ZIP未上传。上一轮会话中央验收记录：主清单320/320，QA交付测试3/3、FW C11编译和主机测试13/13、SCM 23/23（历史R6-R2 ZIP恢复后通过）。本次未重复运行上述测试；KiCad/ngspice/FreeCAD/ESP32-S3目标编译均非本次GPT独立原生复跑。各窗口原生记录应与候选工程字节绑定。
## 缺陷和裁定
- QA REWORK：V311-TRUST-01（可信锚点可由执行者同步伪造）、V311-CLI-02（其他修改入口绕过门禁）；历史22/22原生回归仍通过；SNAP1-HW-01 BAT_RR_N断路、SNAP1-HW-02占位引脚/BQ2970x pin4/6未连；117历史0.35mm/51盘中孔需工艺/授权复核。见4bd8abc engineering/qa/{QA_ADMISSION,TRUST_BOUNDARY_RETEST,POWER_M09_T02_REVIEW,SNAP1_GATE_MATRIX}.json。
- 电源：原始M09 RR单路2.330011V，原判据>=3.90V仍FAIL；44.96ohm负载3.90V需86.7mA，超过报告RR假定62mA上限；四路4.327598V不可替代。QA报告RR过载峰值四路115.97mA、三路178.29mA；低SOC双电池退出未降载3V3 0.456V，220mW降载3.015V。220/320mW及恢复时间口径需统一，D08-B具体阈值未批准，T02不关闭。
- FW REWORK：77ff499 firmware/docs/ic01_r1/IC01_R1_B02_SIGNOFF_REPORT.md 与 ECO_IMPACT_MATRIX.csv M01-M10（4 CRITICAL/4 HIGH/2 MEDIUM）；真实IC引脚及必配外围、10肖特基极性、BAT_RR_N、BOOT/Strapping/UART0/晶振、VBUS检测、USB-C料号、NTC/ADC滤波、扩展IO/ESD、D09差距/契约清理。候选数值需原厂资料验证。协议v1.1.0保留，SW暂停；目标编译BLOCKED（本地缺工具及引脚未定）。
- ME REWORK：b00fd78 mechanical/ME_SIGNOFF.json，RWK-01 C2/C3与FPC碰撞，RWK-02 R_VTH_R2/R_WET_SNS_R与USB壳体碰撞，RWK-03 USB4505-03-0-A 4固定脚/U槽9.24mm/3.16mm高度/BOM，RWK-04 D_SUP_LB板边。257/263封装检查、996组目标装配、14/14公差链、折叠5/5及快拆4/4为交付记录，非实体装配。A0净重40.163g/含8%裕量43.376g，A1估算48.494g；空间43%、7.372cm3非连续余量。
- SCM CONDITIONAL：bc3fefc sourcing/SCM_SIGNOFF.json；P0-01 USB-C一致性，P0-02 FH35C/DF40C真实连接器，P0-03 CSD85302L供应/真实封装，P0-04 EOL麦克风及声孔密封。P1 BQ27427焊盘、价格、PCB3叠层、0201装配、剩余占位件。267项分类239设计/28工艺权衡/0已识别必须激光HDI，非布线实证。PACK142 142mAh/0.535Wh/3.50g/355元；PACK149 149mAh/0.568Wh/4.05g/430元。最新普通付费3740.41、选择性装配2971.42、自装2813.72、局部POFV自装2873.72、理想2635.72、P90 5237.08、HDI 7371.42元；RFQ 0/5，成本门禁开放。ME/SCM彼此引用旧HEAD，下一轮对唯一新MASTER做联合增量签认。
## 管理结论
AR40%、A0 75%、2/11=18.2%、最近正式评分82/100保留；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。当前MASTER原生归档525未连接/478 DRC警告/14 ERC警告/0规则错误/0短路，不作为电气功能通过。仅推进IC01-R1-C双窗口，禁止R2/R4、自动合并、投板、采购、冻结、INT-03放行。