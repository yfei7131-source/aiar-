# IC01-R1-H 中央联合工程验收｜2026-12-07

中央裁定 REWORK / SCOPED_RESULTS_RETAINED / OWNER_DECISIONS_PENDING。DEC-06-R1授权铜层清理源码级PASS_SCOPED；H00-B隔离候选保留、FW主机范围通过、EDA新增检查点连续性反例REWORK。SNAP-1 BLOCKED、FINAL未生成、NOT FROZEN / NOT FOR FAB。AR40%、A0 75%、正式2/11=18.2%、历史82/100（非新评分）；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED、历史19项QA 14 PASS/3 REWORK/2 BLOCKED不变。DEC-11宿主未选。D01–D09、D09-W01、DEC-01–10其余授权边界及未批D08-B/CD-ECO-02不变。

## 实际中央核查
3/3 ZIP、390文件，CRC3/3、主清单384/384（MASTER245/FW99/EDA40）、SHA256SUMS387/387（246/100/41）；原始路径无重复、穿越、符号链接。外部zip.sha256未上传；原始ZIP哈希实际计算见下。FW实际GCC严格编译、19/19 core+6/6 R1-F+6/6 R1-H=31/31；旧QA原始六反例源码编译连接新生产core，0/6复现，上一轮6/6反例历史结果保留；协议v1.1.0 18/18向量实际通过；ELF readelf确认Xtensa ELF32，SHA256 649c4e619dd8a3529e5d72ef306a5f2cbb3d6189509de2dffd9b5816dfbff68e。未独立交叉编译/完整ESP-IDF构建。
三板旧R1-F原始ZIP与新H00-A原始PCB顶层S-expression对象逐字节比较：PCB1仅移除2 segment+1 via，PCB2仅移除7 segment+2 via；12/12删除UUID等于QA固定清单，其他顶层对象无增删，PCB3字节一致。旧三板SHA256与QA锁一致。未独立运行pcbnew对象canonical API及原生DRC/ERC。
EDA v3.2.4实际导入核心，在隔离临时账本验证损坏JSON/空文件/未知schema/无效记录均抛ReplayLedgerError，异常原字节不改；合法隔离初始化未消费False、正常已消费True。额外隔离探针复现检查点同序号不同链可被append_external_checkpoint_record接受，见下。
当前中央环境无KiCad/pcbnew、ngspice、FreeCAD、Xtensa交叉编译器、Windows/WSL生产环境；原生仿真/CAD/49项EDA矩阵及物理指标均仅窗口报告或待验。原厂TLV9022网页资料核查50dB条件为1.8V、60dB为5V，REF35250YBHR为真实TI器件；实际3.05–3.12V保证值仍需独立核实，供应/价格未独立询价。

## GitHub实际远端核查
main审查基线 2620562fb55c034ac8b1fbf47ddf64930f9430a2，16分支、14 PR OPEN。三交付HEAD：MASTER cd3015648d24e9dcad156cdf813907c7d0162c7d PR14（清理独立bbb4ee3d46d0f6fe2199a4b716148a5e0646220f，后续H00-B新增131路径未再修改eco_staging_candidate或contracts）；FW 0ca5e6a92f374685f47fc159b5b1de563b187904 PR12（ahead2/behind0，27变更路径均firmware）；EDA 11ff5973df46d33e61364cec86d9f7558e218fbd PR13（ahead1/behind0，36路径均engineering/eda）。实际本地Git Blob SHA1与远端树24/24关键文件一致（MASTER9/FW8/EDA7，非全包核验）。MASTER根SIGNOFF为交付汇总，未将其视为远端同字节文件；未全量核查。01 QA3d1cf2ff1334ef8740366ea6d895a715c7082e5d、03 SW6b7d4934c4ec42394aa3d0737991bcefb84baadf、04 ME79fe8d93ffc64ab32f90aedfb08dce5acf35b82e、05 SCM77eab5842f4807211f9f505b57e771554f22ac5c、INFRA dd1b01071df9e600a7c5b3b7774a1f2934a8af89 均不变。未合并PR。

## 00 MASTER H00-A：PASS_SCOPED，待01独立签认
DEC-06-R1正式清理候选已执行，3 via+9 stub原子独立提交，中央顶层对象原始字节差分仅删除12项，其他对象零增删，PCB3 SHA256 86c5c84f3a42c59dab76a3557afff309b4793eb9af85261aef14b4e9c2281ab1 不变。新三板338封装/86线段/0过孔由中央读取确认；815未连接/189 DRC警告/0 DRC规则错误/0 ERC为窗口原生报告。历史XTAL_P未授权记录不变，dog-bone禁止。后续候选未改正式PCB。硬件契约更新v1.6.1-ic01-r1h-h00a，FW本轮依授权固定v1.6.0，后续需实际契约差分签认，不视为已整合。

## 00 MASTER H00-B：CONDITIONAL ISOLATED，不授权正式采用
新U38 TI REF35250YBHR 2.500V参考、R_SHED_V1/V2 11.5k/49.9k、U19 Ch2 10ms RC VREF-good blanker；7新增封装，1未布线电阻迁移。窗口ngspice42报告50dB压力3.057427..3.097074V，60dB3.064124..3.090411V，9/9 REF35角通过、3.12V释放；启动1.5/5ms lag HW_SHED_N最大0.03242V，2.95V及REF=0冷启动故障0.028767V。F03 2c3.5ms ESR130% WC50最低3.02158V、t_shed5.738us（相对候选6us仅0.262us裕量）；1c100mW 3.117016V、120mW 2.661416V FAIL。新报告M09复跑0.327858V FAIL，不替代历史2.330011V FAIL或假设工况完全一致，需核对模型/负载版本；T02 OPEN，D08-B未批。
中央源码阅读新增待QA覆盖项 R1H-HW-REF-DYNAMIC-01：H03中REF=0故障从t=0施加，brownout/recovery用固定2.502738V参考；尚不能证明正常运行RC已充电后参考突然失效、短时跌落/恢复或3V3与VSYS非同步时HW_SHED_N保持安全。Ch2 RC存在放电延迟，应构造该反例并联合保证容差/真实启动、POR、传播延迟上限、负载门限，核实器件实际供电及参考输出驱动/稳定性；此为未覆盖验证项，不宣称已复现硬件失败。50dB为1.8V数据手册压力取值，不能凭模型PASS宣称3.08V原厂保证；保留R1F-HW-CMRR-01待独立QA。
隔离H00B板345封装（190/139/16）、KiCad/FreeCAD原生报告0 DRC err/0 ERC，0/13378器件、0/1430结构碰撞。没有正式ECO批准。新增U38为DSBGA，核实制造、器件原厂厚度、焊盘及供货；不能以普通通孔优先推断DSBGA制造可行。REF3425 SOT23-6高度替代仅候选。
U5-05F 16精密分压料：窗口仿真拒绝0201 1%（-116.82mA逆向工况），Option C 16x0402 0.1% 20k/200k/187k+4x3M迟滞电阻，142.5uA总静态电流（+123.5uA）、0稳态反向/-1.676mA瞬态峰值，+22.51元；仅研究，尚未在隔离U19 PCB实际实施，需01/04/05签认，不能宣称闭环。
ME：局部APG_R避让3mm候选，报告最坏净距+0.110mm、-0.002g，04尚未独立签认热路径、绝缘与装配。结构/光学/整机重量决策不变，非实体。
成本：H00-B电源增量46.57元，Option C增量22.51元，合计69.08元。按R1-G未批准2999.29候选机械加算3045.86/3068.37元；按同版3039.64加算3086.21/3108.72元。均为跨版暂估，需SCM同版采购量/税运/备件/供应复算；RFQ0/5发送、0/5报价仍为上一轮状态。A0预算3000未通过，不采购。

## 02 FW：CONDITIONAL
31/31主机测试、原始QA六反例0/6、18/18协议向量实际中央验证。新异步OCV状态机、SEALED访问检查、有限超时重试、IRQ RTC安全锁存及任务级双槽持久化、保守掉电恢复代码候选。ESP_PLATFORM真实RTC/NVS适配源码存在但未完成ESP-IDF编译及实板，不以mock和Xtensa core ELF代替。保持实体t0–t5、RF/负载时序、USB、硅片OCV及电芯SOA未验。TRM引用与R1-F契约元数据修复，待H00-A v1.6.1接口增量签认；H00-B新契约未获批。六反例主机范围有效，01独立验证待安排。

## 06 EDA：REWORK，保留v3.2.4有效成果
窗口报告8套49/49，包括新增9/9、历史40/40；未独立复跑原生矩阵。中央底层验证旧R1G-EDA-LEDGER-01损坏/空/未知schema/无效记录拒绝且零文件漂移，正常消费可识别；独立QA信任根设计、双根域、执行器/依赖摘要与证据绑定已交付候选代码。新增中央缺陷 R1H-EDA-CHECKPOINT-01（P0候选安全阻塞）：在临时隔离域构造同一ledger_id、相同sequence_number=2但不同有效链tip的账本版本，实际调用append_external_checkpoint_record得到两个sequence=2检查点、不同tip，验证器随后接受最新检查点且原第二消费身份is_replayed=False。helper仅拒绝序列降低，未强制同序列内容一致或新序列包含已封存前缀。此为特权检查点封存辅助函数隔离反例，不是实际生产攻击或完整生产绕过。要求同序号仅幂等同内容，新序号严格证明旧链前缀一致；检查点追加锁/账本一致读取、fsync错误fail-closed及崩溃恢复需定向复核，不能以操作者可信替代代码检查。不清空账本，不重做全部执行器。真实独立检查点域、宿主管理员、根公钥带外确认及生产部署未授权。新版Stage1未独立准入，Stage2–7 BLOCKED，formal_routing_authorized=false。

## 后续建议（未下发）
建议IC01-R1-I按依赖：01 QA/04 ME/05 SCM固定H00-A/H00-B/FW候选增量验收（H00B仅隔离不变更正式工程，01含REF运行期故障及保证容差/固件目标约束）；06 EDA先修R1H-EDA-CHECKPOINT-01并增量回归，然后01独立新版EDA验收。00/02保留候选等待定向反馈，03/INFRA暂停。H00-B正式集成、U5-05F Option C布局、APG结构变更以及成本方案各自另行批准；不放宽现有门禁。PROMPT-QA V1.0保持冻结。未实际执行下一轮。

## 原始ZIP SHA256
- ZYD_HALO_IC01_R1_H_00_MASTER.zip a719efde13ec5494e180c27233fb333c2b2f21a10149b8c9da7ef1eab0d46d05
- ZYD_HALO_IC01_R1_H_02_FW.zip e983204f92418b0343a9d5d73f45dc5bc39659f64f9ccffae64395ada51aa13d
- ZYD_HALO_IC01_R1_H_06_EDA.zip 9169dd7af02ab77f5a983364e656acb4a9e3bec6abee84d4fb44dc49a157f058
原始ZIP二进制未上传main。
