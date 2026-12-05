# IC01-R1-D 中央独立验收
2026-12-06 | REWORK / WAIT_INDEPENDENT_QA | SNAP-1 BLOCKED | FINAL NOT_GENERATED | NOT FROZEN / NOT FOR FAB

## 实际验收
两份原始ZIP CRC 2/2；331份文件，主清单327/327大小和SHA256一致，外部SHA256SUMS329/329，完整覆盖，无重复、路径穿越或符号链接项。MASTER pre_snap内部清单56/56；仅证明本包内部一致，不替代与历史原字节比较。两个候选HEAD与PR实际核实一致，14 PR OPEN；关键11份本地原始字节Git Blob哈希与远端一致（MASTER 3 PCB、pin/power/BOM报告；EDA 3核心源码、V321测试源码及JSON）。没有声称全量远端逐文件校验。

## 00 MASTER
实际解析三板330封装/96段走线/3过孔；原生交付DRC JSON 796未连接(423/313/60)、188警告(96/88/4)、0规则错误/短接、0 parity；ERC报告0。三板实际SHA256与post_zonefill报告匹配。相对R1-C 314/303/17/732，净增16封装、减207走线/14孔、未连接+64。交付摘要的零悬空不得等同零未连接；区分孤立铜与待布线。UUID报告称删除212线新增5线、删除14孔新增0，实际独立UUID授权白名单尚未验证；不以删铜计进度。3颗历史0.35/0.20mm孔、1盘中孔及dog-bone普通TH方案待QA/负责人批准。
HW-DOC-01未关闭：原始REAL_PIN_MAPPING_AUDIT及COMPONENT_DATASHEET_EVIDENCE对TUSB320LAIRWBR引脚文义与实际PCB冲突。TI SLLSEQ8D第3页 https://www.ti.com/lit/ds/symlink/tusb320lai.pdf 证实实际U35 1 CC1/2 CC2/3 PORT=GND/4 VBUS_DET/10 GND/11 EN_N=GND/12 VDD=VSYS方向基本相符，完整功能/外围仍待验证；不得误称该7脚实际错接。实际U6/U21 BAT/SRX不同网络、U1.39/40映射U2_INT_N/HW_SHED_N；其余MPN、同源映射和电路功能需QA逐一验证。
电源8/8交付原生run退出0、8/8网表SHA匹配；原始T07 9362数据行40列，独立计算3–19.5ms窗口10工况最小值与原报告一致（3ms 3.066239V、5ms 2.974420V、12ms 2.350180V、纯软件5ms 0.108186V、PACK149双电池2ms 2.735457V、1c实时1.179305V、1c稳态100mW 3.142393V）。初始启动低压不在该测量窗口；不可代表全程或物理测试。PWL人为设定FW响应，3.5ms未经直接边界证明；100/120mW单电池候选不一致；400mW不同模型口径需区分。M09 2.329902V FAIL、T02 OPEN、D08-B具体判据未批准。
ME交付FreeCAD模型12121器件间/1173器件-机械检查零干涉，330封装解析、324实体封装，6非实体排除说明需独立复核；3处0.30–0.35mm边距警示。NTC距主热源2D约4.859mm（轴向4.85mm，历史30.21mm），温升未验证。PACK142 A0净39.624g/含裕42.794g候选，未实称。D09-W01已正式冻结，双目光学6–8g，结构/电池净减2–3g为后续任务，不能计作已减重；≤50g硬门禁与<40g目标不变。
SCM 66行MOQ金额独立复算3343.41元/逐行零漂移；PACK142普通TH自装2960.60元为条件估算，余39.40元，POFV3020.60元，149 TH3035.60元，正式RFQ0/5。实际采购、物理电芯SOA/ESR、热/装配/声学/称重等未执行。
## 06 EDA
v3.2.1交付48/48原生隔离测试报告（22+14+5+7）；GPT在临时合成路径上执行13项底层检查（正常、hardlink、symlink、formal、sibling、aux、无效/未授权context等），13/13符合预期，3份合成文件原字节不变。非整套CLI/真实写入/竞态/原生KiCad独立回归。源码集中式路径/输出/context检查有实质变化，CODE及ISOLATED_TEST为候选、非QA签认。Python私有注册表不是OS安全边界；真实生产独立可信根、非特权UID、只读正式树、专用可写沙箱、回放账本及事务恢复需独立验证。DEPLOYMENT BLOCKED / QA_ADMISSION WAIT_INPUT。禁止正式布线。
## 中央裁定
MASTER REWORK；EDA CONDITIONAL CANDIDATE / PRODUCTION BLOCKED。未安装KiCad/ngspice/FreeCAD/Xtensa工具链，本会话仅原始文件/记录解析、数值复算及上述Python底层独立测试，不冒充原生复跑。AR40%、A0 75%、2/11=18.2%、历史正式评分82/100不变；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED。SNAP-1 BLOCKED。两份原始ZIP仅登记真实哈希，未上传main二进制。详见NEXT_TASK_PLAN.md，未下发新任务。
