# IC01-R1-I 中央联合工程验收
日期：2026-12-07。中央裁定：REWORK / SCOPED_RESULTS_RETAINED / OWNER_DECISIONS_PENDING。管理快照，非工程冻结或生产批准。
## 基线、交付及完整性
main验收前 af7bcc59b2862168f8beaa106d16c16626a8f14e；任务规划 a3cd3c00b1f10217879705b7ecb4e20b319eb08a。16远端分支，14 OPEN PR，0 merged。四个交付提交的父版本均匹配任务基线。
|窗口|固定交付HEAD|ZIP文件数|清单|SHA256SUMS|ZIP SHA256（中央计算）|
|---|---|---:|---:|---:|---|
|01 QA|684702c7c579a6bedbdae02c00173506b032cdb8|14|12/12|13/13|394d02b17478c997eb94788630cd5037217be2a24096018875721130b2bb301c|
|04 ME|62182daf8f9974387442a0b2f643472c5f30d0a0|16|14/14|15/15|4366ea56990b73b4c0d8c919a3baf29ac029186028f0d8ef9d7ad36f90eefcd7|
|05 SCM|7f4cd81ac9ddc395cd09cd00ee5041b34a0646e9|108|106/106|107/107|647eb597f906d3f65a98e0578fa0532e33d9eab6548baea43c7e4d3afe367882|
|06 EDA|2ea4779aef389d5b846d38280ea2cd12793d311e|31|29/29|30/30|e0a1fb21272bf8337bcd4af612ddeb6643a54ad74b218f4afe200700e71f49e2|
CRC4/4，路径安全及重复检查通过，169文件、161/161清单、165/165摘要。四份外部ZIP SHA256未收到，二进制未上传main。远端commit文件索引与本地完整Git Blob SHA-1逐项核对56/56（7/10/14/25），四份根SIGNOFF与远端Blob一致。SCM包重复3,358,738字节历史ZIP，记录交付冗余，不影响本次有效结果。
## 01 QA：REWORK，保留限定通过
本轮中央实际执行交付一致性7/7，非原生硬件/固件测试。QA报告12/12铜层授权对象删除、0其他增删、PCB3不变，结合R1-H中央独立差分，DEC-06-R1限定清理最终签认可保留；不授权正式布线。338封装、86走线、0孔；窗口原生815未连接、189警告、0 DRC规则错误/0 ERC。XTAL_P历史未经授权删除事实保留。
H00-B动态REF故障7/7窗口反例，最长危险释放2.0959ms，2.15V部分跌落可永久危险释放；3V3过冲误触发及残余RC故障。静态50dB压力3.0552–3.0993V不构成3.08V原厂CMRR保证。Option C MCP6566 VOS=-10mV反向偏置-15mV时-116.8075mA（4.2V）、-105.9003mA（3.2V），拒绝正式采用。M09历史2.330011V FAIL与H04 0.327858V FAIL分别保留；T02 OPEN，D08-B未批准。FW结合R1-H中央31/31及本轮QA报告，Host C11六反例0/6复现、6/6整改、6/6历史回归、10/10新边界、协议v1.1.0不变；完整ESP-IDF及实体仍BLOCKED。本轮未原生复跑ngspice/GCC目标固件。
## 04 ME：CONDITIONAL
窗口FreeCAD 1.1.3报告10项变更器件、0/90机械和0/899器件碰撞；U38至APG最坏0.365mm。APG 3mm避让平面WC改善-0.055至+0.110mm，但Z注册-0.080mm及0.40mm连接区撕裂风险未关闭（R1I-ME-APG-01/02）；U38距板边0.545mm（R1I-ME-DSBGA-01）。B2单片截断仅候选。Option C 16/16原位冲突，迁移13个邻近0201后空间可行，未布线、未电气通过。中央实际复算126行质量裕量，最大舍入差0.000048g；PACK142 H00B单独 A0 W0/W1 40.2240/39.0169g，A1 7g 40.6976/39.4906g；H00B+APG+Option C研究 A0 40.2505/39.0435g，A1 40.7242/39.5172g。含8%一次，互斥结构，非实测，候选不可直接叠加。当前环境无FreeCAD，原生复跑未完成。
## 05 SCM：CONDITIONAL，成本硬门禁未通过
中央实际执行完整SCM测试44/44（本轮专项4/4包含在内）。H00A 3039.64、H00B 3086.21、H00B+Option C 3108.72元；AXI候选3163.91/3186.42元。跨版本3068.37不作正式成本。数量优化及178元RFQ降本仅模型预期，未取得报价；RFQ 0/5发送、0/5报价，WAIT_SEND。24条返工BOM锁保持；CD-ECO-02候选、03拒绝，未采购。供应报价与原厂保证未独立实时核实。
## 06 EDA：REWORK
v3.2.5窗口5/5套件、35/35组通过；中央实际运行交付halo_trust_core.py独立隔离探针：同序同内容幂等、同序异链拒绝、新序前缀断裂拒绝、合法追加通过。原R1H-EDA-CHECKPOINT-01的核心冲突子项验证通过，完整持久化安全门禁不关闭。当前环境无pcbnew，完整原生矩阵、Windows NTFS和生产部署未复跑。
新增中央P0 R1I-EDA-DIRFSYNC-01（隔离代码反例，非生产攻击）：构造有效v4临时账本并封存序号2，合法追加至3；构造合法序号4，使用mock os.fsync，仅当stat.S_ISDIR(os.fstat(fd).st_mode)时抛OSError(EIO)，文件fsync照常。append_external_checkpoint_record返回REPLAY_CHECKPOINT_PERSISTENCE_FAILED，但实际检查点由序号3变4；在相同故障持续时再次封存，幂等分支直接返回序号4成功，未重新证明目录持久化。临时文件残留0。现有SEC-I03注入所有fsync失败，在文件替换前即失败，未覆盖后置目录fsync。修复建议：区分失败前后提交状态，后置同步不确定时阻断成功/后续消费或执行可验证恢复；测试持续故障、恢复、重启、并发及replace失败路径。禁止扩大到生产账本、密钥、正式硬件。Stage1未准入，Stage2–7 BLOCKED，DEC-11宿主未选。
## 治理及后续
AR40%、A0 75%、正式阶段2/11=18.2%、历史82/100不变；38门禁6 PASS/29 OPEN/1 CONDITIONAL/1 FAIL/1 BLOCKED不变；SNAP-1 BLOCKED，FINAL未生成，NOT FROZEN / NOT FOR FAB，formal_routing_authorized=false。00 cd3015648d24e9dcad156cdf813907c7d0162c7d；02 0ca5e6a92f374685f47fc159b5b1de563b187904；03 6b7d4934c4ec42394aa3d0737991bcefb84baadf；INFRA dd1b01071df9e600a7c5b3b7774a1f2934a8af89保持。四窗口交付完成，后续任务待负责人批准，未下发R1-J或INT-03。建议00电源定向修复、06仅目录持久化修复，04/05仅在新ECO影响明确后回归，01独立验证新候选。PROMPT-QA V1.0不变。仅管理文件同步，不合并工程PR、不正式冻结、不采购、不投板、不启动正式自动布线。
