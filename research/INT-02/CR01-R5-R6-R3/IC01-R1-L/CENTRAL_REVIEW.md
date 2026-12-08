# IC01-R1-L 中央限定验收及负责人决策
2026-12-08 UTC+8 | REWORK / SCOPED_RESULTS_RETAINED / OWNER_AUTHORIZED
## 证据与版本
原始四份ZIP 133文件，内外CRC 5/5，外部SHA256重新复算4/4。上一轮中央报告记录MANIFEST125/125、内部摘要126/126、独立测试11/11；本次仅重核外部摘要、CRC、QA缺陷矩阵、四分支SIGNOFF及实际HEAD，不冒充重跑历史测试。
|窗口|远端HEAD（本次实查）|SIGNOFF Blob|ZIP SHA256|
|---|---|---|---|
|01|d2cd80bd231419ca82fb305e58c864b41020b3cf|afc087d30c14aeca5c63c1848da931529cc83993|6f980ccdc3887cd07f3a794ce64370c37d28d488260aa27191fd7db7d425ac87|
|04|3a33999549dc636de5f0bb83446d18856c6ac020|c941a1c8140a5497f38c5a6f2c118439583eeaa4|d78bffe8850acad16b88970bee6d4d2cda8f66039b9c9867504235ac8cd4f8b2|
|05|91e7002316ba14df88d6ef40b8f2a89a1e5cabc6|c86c3081531d89f7bdbbf215df04103901a36591|4ae34ada0d4f2074e1f7824de6e980e69167a3efcd8b1882fe6491fad91d13d3|
|06|374018b7bfbea621a95bfebc5d33f70ca6fcb2b9|1a3aed3c74c74a0af0d2c6c454a4946035298ca1|47cbd1a52adc6c9a2a45caf61f0467ef9a21ecc84254e4f2a6cc472152e99776|
MASTER 1db37ef340f7be0386f54af3e274f8d554732c5b 不变。原始ZIP未上传。无原生工具重跑、实体、物理断电或全量远端Blob核验。
## 技术裁定
01 REWORK：200ms模型单电池100/120/180mW均FAIL，原生最低-0.019037/-0.022470/-0.032675V（模型非实体），双电池DET-L/R最低3.053107V，结束3.118848V，仅模型限定通过。撤销100mW候选PASS，保留历史M09。
新增六项 OPEN_REWORK：
- R1L-HW-K03D-CHATTER-01 P0：40–250mA正常正向负载持续振荡140kHz–1.18MHz。
- R1L-HW-WINDOW-100MW-01 P0：100mW持续供电失败，38.1mA限流与转换损耗，需真实功率账本。
- R1L-HW-K03D-TPD-01 P1：低过驱延迟及50mV/us压力反向电流超10mA。
- R1L-HW-K02B-CH2-01 P1：正常3.8V容差假触发。
- R1L-HW-K02B-POR-01 P1：U40 10nF约40.04ms典型，接口不一致。
- R1L-HW-K02B-VPOR-01 P2：U39低于VPOR模型及异步反灌毛刺。
04 CONDITIONAL：U39前置候选，最差间隙0.110mm、距U19约30.65mm，保留R1L-ME-PIN/SAT/ROUTE/RWK-01（以原签认为准）及历史DSBGA/APG缺陷。+0.0176g；TR90 PACK142 A0 39.0653g，A1 6/7/8g为38.459/39.539/40.619g（8%裕量模型，非实物）。结构未冻结。
05 CONDITIONAL：77行同版成本3281.45/3359.15元，120.55元零换料候选，RFQ目标178元未实现，0/5发送/报价，240元耗材保留；R1L-CREDIT-AUDIT-01修正27.83元多抵扣。CD-ECO-02候选，03禁止；不得采购。
06 CONDITIONAL：v3.2.7四项PROOF候选整改，原始测试36/38（两旧版硬编码断言失败保留待QA），Stage1待独立复验；Stage2–7 BLOCKED，Windows生产BLOCKED，真实断电NOT_RUN。
## 负责人已批准 DEC-29～36
29 限定接收四窗口成果、REWORK及原进度不变。
30 登记上述6项电源缺陷，撤销100mW候选通过，保留历史失败及安全门禁。
31 00针对六项缺陷根因整改、允许隔离替代拓扑研究，不批准正式ECO。
32 保留U39前部占位、TR90及CAD候选，不冻结、不批准APG切口或板框扩容。
33 批准同版成本估算及120.55元优化候选，保留RFQ授权，不批准采购付款及换料冻结。
34 固定374018b7，01独立验证PROOF-01～04及历史回归，06暂停；Stage1独立准入不变。
35 R1-M 00/01并行，其他按依赖暂停，INFRA BLOCKED。
36 同步管理记录及独立提示词，保留自动ZIP和外部SHA256，不合并工程PR。后续审批附大白话、影响及推荐。
## 不变门禁
AR40%、A0 75%、2/11=18.2%、历史82/100；38项6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED；D08-B未批准、T02 OPEN、M09 FAIL、CMRR及实体DET/SOA BLOCKED；DEC-11未选；SNAP-1 BLOCKED，FINAL未生成，NOT FROZEN / NOT FOR FAB，formal_routing_authorized=false。D01–D09/D09-W01保持，A0≤3000元目标2000元、整机≤50g/<40g优化、光学6–8g。KiCad9.0.9主平台，嘉立创071228ff仅辅助候选。禁止正式ECO、正式布线、采购、制造、生产部署、生产密钥及真实账本、工程PR合并、INT-03。未选择事项待批。
