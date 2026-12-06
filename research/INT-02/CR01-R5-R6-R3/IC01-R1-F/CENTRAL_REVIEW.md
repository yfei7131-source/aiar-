# IC01-R1-F 中央联合工程验收｜2026-12-07

中央裁定：REWORK / CONDITIONAL CANDIDATES RETAINED / OWNER_DECISIONS_PENDING。SNAP-1 BLOCKED；FINAL未生成；NOT FROZEN / NOT FOR FAB。AR40%、A0 75%、正式阶段2/11=18.2%、历史评分82/100不变（非本轮新评分）；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED不变。继承19项QA专项14 PASS/3 REWORK/2 BLOCKED，不以新增窗口自述关闭历史门禁。

## 实际中央验收证据
- 4/4 ZIP，349文件；CRC4/4，主清单341/341，SHA256SUMS345/345；路径无穿越、重复及符号链接。外部SHA256文件未收到。原始ZIP二进制未上传main。
- GPT实际GCC C11核心19/19与R1-F专项6/6，SCM Python unittest36/36，共61/61。readelf确认ESP32-S3交付ELF为Xtensa ELF32，未独立交叉编译。F03原始波形12/12工况3–19.5ms最低电压复算匹配，非重新SPICE求解。实际读取三板文件统计338封装/95线段/3孔，原生报告817未连接（442/315/60）、195警告（106/85/4）。本环境未独立运行KiCad、ngspice、FreeCAD、WSL/NTFS/DrvFs部署、真实物理测试。
- 关键远端Git tree Blob与本地ZIP原始字节计算14/14匹配（MASTER4、FW4、SCM3、INFRA3），非全量远端Blob核验。16分支、14 PR OPEN、0合并。main审查起点98622a5ba2def0882f2a435cea3d8b994c524ea1（仅新增冻结PROMPT-QA规则，相对授权基线无工程变化）。
- 正式R1-F任务输入仍锁定a4ff595f6e62352c9c8c6b3e89e215a176f6051d，不以新main替换。

## 候选版本
00 MASTER agent/master-r5-r6-r3 32aa4c89694ee1cde41ece02cd264523a6ecfe06 PR14。
01 QA agent/qa-02 bbb89bd6053854618cdcb22d39d3e9f0dfaeba95 PR11。
02 FW agent/fw-02 329b4a60ae3851d9345cb4744887153e38ed91ac PR12。
03 SW agent/sw-02 6b7d4934c4ec42394aa3d0737991bcefb84baadf PR10。
04 ME agent/me-02 639b3ad58441489aed3ab9429f6ce163c26e34a1 PR9。
05 SCM agent/scm-02 d43bdfb9eb03d4ea22689597ebfb226196ce73a4 PR8。
06 EDA agent/eda-03 215e90f86ca5869c6278d7cc8cea434b7d8d9e04 PR13。
INFRA agent/infra-r1f 7aa00eecc97f924b110226147537ca43a38f3897，无PR。

## 00 MASTER：REWORK，候选保留
TLV9022DSGR WSON-8 0.80mm、20k/13.7k 0402 0.1%分压、100nF旁路、Samsung CL05A475MP5NRNC；候选原理图/PCB/BOM/仿真联动。报告主要0–60°C阈值3.05312–3.09770V、3.12V恢复2.9216V、冷启动模型4/4。新增中央缺陷 R1F-HW-CMRR-01：额外CMRR stress_hi Vrise=3.10078V >3.10V。原厂SNOSDA3H §5.9 CMRR在5V保证60dB、1.8V保证50dB，需针对真实供电/共模及容差叠加证明适用边界，不能用典型曲线豁免。原厂资料 https://www.ti.com/lit/ds/symlink/tlv9022.pdf 。不得放宽安全判据。
F03波形复算：双电池3ms 3.0512V，3.5ms 3.0277V，3.5ms+30%ESR 3.0074V（裕量7.4mV）；4c400mW+30%ESR 3.1144V；1c100mW 3.1254V/ESR130% 3.1159V；120mW 2.6710V/2.6595V FAIL。M09 2.330011V FAIL、T02 OPEN、D08-B未批准；真实RF停止、ISR及负载时序/电芯SOA待实体。
PCB统计337→338封装、95→95段、3→3孔、812→817未连接、196→195警告。0规则错误/0 ERC为交付原生报告。12对象白名单（3 via+9 stubs）仅隔离副本测试，尚不批准删除。隔离副本报告PCB1未连接442→442、PCB2 315→313，警告106→104/85→81。禁止原dog-bone，历史XTAL_P未授权删除保持披露。待01独立核对UUID、对象哈希、原铜、实际连通性再提交负责人二次审批。
ME报告338封装0/12741器件碰撞、0/1388结构碰撞，+0.008g估算。U19到APG 0.27mm名义/0.23mm计锡膏；C_FG_VDD_R迁出FPC，待04独立最大公差、装配/质量签认，不能视为实体通过。

## 02 FW：CONDITIONAL
两历史GAP已提交生产核心代码候选；中央C11独立25/25通过，保留SOC来源、OCV重同步、CRC双层持久化实现。新Xtensa ELF存在，完整ESP-IDF烧录镜像、实际RTC/NV存储与物理时序未验证；需01独立检查BQ27427 OCVTAKEN新鲜性、SOFT_RESET后的异步完成/超时边界、真实硬件契约增量，不能以mock代替实体。原厂TRM https://www.ti.com/lit/ug/sluucd5b/sluucd5b.pdf 。不正式关闭物理门禁。

## 05 SCM：CONDITIONAL / WAIT_SEND
36/36中央独立测试。数量优化56.46元，ECO前2999.99元。SCM旧TLV9021路线3030.51元不再代表MASTER新候选。MASTER最新ECO增量36.95元，按2999.99+36.95暂估3036.94元，超3000硬上限36.94元；须05对新MPN/数量/税运及备件逐项复算，不能冻结。CD-ECO-02未批准，03拒绝，80元不扣。16颗历史分压料仍待供应核实。正式RFQ 0/5发送、0/5报价，待授权渠道及验证联系人。禁止采购/付款。

## INFRA：BLOCKED，预备成果保留
独立分支已建立。报告原生ext4 halo_exec及ro bind预备部署、26/26权限挂载探测；当前中央无法重跑宿主。公钥未安装、离线签名及独立指纹待核实；同一Windows会话可wsl -u root，DrvFs可写及bind mount重启持久化未闭环。固定v3.2.2缺少签名target_class及路径绑定、测试/正式授权命名空间绑定、两种准入凭证独立保护/审计；另有manifest模板字段漂移。GAP-V322-M04-01..03及OBS-04保留，需负责人批准06最小代码修复及独立QA后再部署。不得借签名请求或MASTER前缀替代强制分类。阶段1限定PASS；阶段2预备部署部分完成但生产BLOCKED；阶段3–7 BLOCKED；QA_ADMISSION BLOCKED；formal_routing_authorized=false。

## 后续建议（尚未下发）
先01针对00电源保证边界、白名单与02新增固件做独立增量核查；04仅实际ECO公差/质量；05对MASTER固定ECO复算及RFQ准备/渠道确认。06及INFRA后续需批准最小安全实现与独立宿主治理路线，不擅自改代码或系统权限。待负责人批准后再执行铜清理、生产签名及正式布线；D08-B具体包络仍待审批。PROMPT-QA V1.0适用于后续提示词质量审查。不得重复已完成任务，不放行INT-03、不合并PR、不投板。

## 原始ZIP SHA256（本地实际计算，非二进制上传证明）
- ZYD_HALO_IC01_R1_F_00_MASTER.zip: 7a4c722442b4e27e7bc00e257ec7f3146b14f8654f189110a7dfbe377cec2d45
- ZYD_HALO_IC01_R1_F_02_FW.zip: f07a3ba25d354dd647fb0c3d86389182613818a769e7b86b0f2b54ddb01fe2da
- ZYD_HALO_IC01_R1_F_05_SCM.zip: 792049d0d18ffc5ca21aca472bc303acd8e89211c46e35ff60854ac0b4f77782
- ZYD_HALO_IC01_R1_F_INFRA.zip: 7261ca8018303048c5b0829c9819f2a2adde6cf079c8d4f86163f7149325fb9a
