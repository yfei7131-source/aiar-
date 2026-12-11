# IC01-CONV-01｜DEC-159 唯一正式执行入口 V1.0
负责人已批准DEC-159：本入口仅覆盖原合同中例行“预检后中央再放行”的调度要求，其他条款、固定输入、权限、交付、技术门禁全部不变。只在各角色实际关键条件满足且无须中央裁定的变化时继续执行，不允许把CONDITIONAL_PASS或PARTIAL_UNVERIFIED自动当PASS。原预检已完成摘要交付，不重跑整套预检。
## 固定输入
- 原研发合同（包含14份固定输入、全部验收和交付要求）：https://github.com/yfei7131-source/aiar-/blob/fd1622cd167c56df5c42a179f216dd1e6023aa14/research/INT-02/CR01-R5-R6-R3/IC01-CONV-01/TASK_CONTRACT.md | Blob ef890ebb1470f47c110d2504526f82eb39e45320
- 原PROMPT-QA报告：https://github.com/yfei7131-source/aiar-/blob/fd1622cd167c56df5c42a179f216dd1e6023aa14/research/INT-02/CR01-R5-R6-R3/IC01-CONV-01/PROMPT_QA_REPORT.md | Blob 251c0d81689f8c99f490f667939badea2f52754c
- 中央预检接收：https://github.com/yfei7131-source/aiar-/blob/7b54e35547f28099dce174c894c44a577a964993/research/INT-02/CR01-R5-R6-R3/IC01-CONV-01/PREFLIGHT_CENTRAL_REVIEW.md | Blob ea87a1c3b371952032ed6494dd59c42ac9f7b2b9
- DEC-158：https://github.com/yfei7131-source/aiar-/blob/99a8184d3748e32fa6b40a77848051c76bd7e1f0/research/GOVERNANCE/RD-REFORM-V1/DEC-158_EXECUTION_EFFICIENCY.md | Blob 94d7ae02196063f976181145d76988fb4b8f6528
## 1. 内嵌增量准入（不得另起任务或重复完整预检）
复用已核且未变化的固定文档/Blob/环境证据，确认当前工作区与两固定工程父无漂移、无重复输出；只补查上次PQ07条件及PQ10未验证关键项。逐角色记录实际条件、必要命令、退出码及证据引用：固定输入可读、所需Python/JSON/CSV/ZIP/SHA工具实际可用、资源足够、工作区及研究目录写权合法、Git分支及正常推送权限已有可信证据；不做无关凭据读取、不做写入探针、不安装、不清理。授权本身不代表实际权限可用；无证据不得标PASS。原厂资料缺失只阻塞对应证据项，RFQ条件不足WAIT_SEND；本轮仍仅核查与审核稿，不新增发送权限。无法确认核心条件或遇重大安全/关键版本/权限变化及中央必须裁定事项，停止相应角色、记录BLOCKED及证据，独立另一角色在其自身条件满足时可串行执行。不重复询问已知事项。将增量准入记录纳入各角色SIGNOFF及必要日志，核心条件实际通过即按DEC-159直接执行，无需再次例行等待中央放行。禁止自称中央独立验收。
## 2. 00 MASTER / HALO-CONV-01-FACT-00
branch agent/master-r5-r6-r3；父 d1cd3a86388016a6d096040155975e49e383674a；唯一写目录 engineering/master_r5_r6_r3/convergence_01/fact_01/。
按原合同F01～F04执行：以固定OD367/PP363及ME/SCM账本按(variant,uid)连接，730条=710贴装+20非元件；优先U38/U39/U40_G12/R_SHED_V1/V2，保留原始冲突及证据，不选定生产替代；每候选221历史未知位逐项分类，共用证据去重，精确MPN、XYZ、公差、设计数量、采购映射和来源不能证实则UNKNOWN。完成原合同六项文件及真实正常/负控制验证，保留原始日志。不得改生产网表、BOM、PCB或固件。
## 3. 05 SCM / HALO-CONV-01-EVIDENCE-05
在00结束或真实BLOCKED后才切换；branch agent/scm-02；父 041676c78a0b888867cb842455f3af4437ca25e2；唯一写目录 sourcing/convergence_01/evidence_01/。
按原合同E01～E03执行，优先电芯SOA/DCIR/低温老化、比较器低过驱MAX、Pogo、MLCC有效容量、普通通孔及真实尺寸/报价。只补新证据，区分保证/典型及工况，不重算无变化成本。RFQ01～05仅原范围的条件核查与审核稿，新增询价参数列待审，不发送新文本，不采购、付款、披露私有CAD。实际现金无证仍UNKNOWN。完成原合同五项文件、必要原件及日志。两角色只消费原固定输入，不消费本轮对方动态HEAD。
## 4. 独立交付与停止
每角色分别执行原合同独立普通Commit、授权路径差分及真实远端回执、内层MANIFEST/SHA256SUMS（自引用排除）、关闭最终内层ZIP后计算独立SHA256，再打入外层ZIP并验证CRC、路径与摘要。输出 ZYD_HALO_CONV_01_FACT_00_DELIVERY.zip 和 ZYD_HALO_CONV_01_EVIDENCE_05_DELIVERY.zip，不另总ZIP。无法推送/打包如实记录，不造Commit/回执；未准入角色不制造空工程成果或假ZIP。只保留必要增量证据。一次定向根因研究和必要回归，无新证据即WAIT_EVIDENCE；不无限循环。
仅Codex一个窗口、活跃角色≤1；继承DEC-01～159及原合同所有技术门禁。01隔离/02、03 HOLD/04 WAIT_PIN/06只读/INFRA BLOCKED；电源WAIT_EVIDENCE；不做新电源仿真、生产整改、正式ECO/布线、采购付款、制造、部署、实体带电、PR合并或阶段晋升。中央VERIFY-01由GPT执行。完成后仅报告实际角色状态、Commit、交付包及剩余阻塞。
