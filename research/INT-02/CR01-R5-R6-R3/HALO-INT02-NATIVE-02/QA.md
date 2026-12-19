# PROMPT-QA V3.0 | DEC331 R1 中央设计自审
合同及入口连同其强制引用审核。初稿发现旧表名含234但有256行，补入两类实测标签并要求端点复核。未给初稿追溯打分。V01～08核对版本、权限、隔离、依赖、产品、历史反例、证据及放行，未发现设计否决或阻断性设计P0/P1。工程遗留不随评分关闭。
合同 A8/6/6/5 B5/4/5 C5/5/5/4 D5/5/5/5 E5/5/4/5 共97；入口另扣C首项1分共96。扣分为云环境待核、跨文件依赖、工具兼容和短入口依赖合同。各37 PASS，3 UNVERIFIED。DESIGN_QUALIFIED / CONDITIONAL_T0。非独立第三方评审。
EXECUTION.md blob 69883610d2965d6a6ccd26ef37cd8d749b38e60a
GEMINI.txt blob 6552d46b0119e3f67a7603bcfadd9a4e6b04ad3d

|编号|核查|合同依据（入口强制引用）|合同|入口|
|---|---|---|---|---|
|PQ01|低效执行|§2先尾板|PASS|PASS|
|PQ02|重复研发|§1继承父版|PASS|PASS|
|PQ03|重复或无关测试|§4按增量|PASS|PASS|
|PQ04|多余指令|§1单入口|PASS|PASS|
|PQ05|无效中间步骤|§1一次准入|PASS|PASS|
|PQ06|技术错误|§2分项统计|PASS|PASS|
|PQ07|真实链接|§1主干实读|PASS|PASS|
|PQ08|固定版本|首段双父版|PASS|PASS|
|PQ09|工程输入输出|§1/4单包|PASS|PASS|
|PQ10|未经核实假设|§3未证|PASS|PASS|
|PQ11|职责重叠|§1唯一写者|PASS|PASS|
|PQ12|文件冲突|§1隔离|PASS|PASS|
|PQ13|无效等待|§1局部继续|PASS|PASS|
|PQ14|循环依赖及错误准入|§2先端点|PASS|PASS|
|PQ15|并行效率|§2按板|PASS|PASS|
|PQ16|虚假测试及验收|§4原件|PASS|PASS|
|PQ17|历史门禁|§3门禁|PASS|PASS|
|PQ18|未经授权修改|§1/4授权|PASS|PASS|
|PQ19|异常处理及失败回滚|§4回滚补传|PASS|PASS|
|PQ20|真实工程交付及复现证据|§4复现|PASS|PASS|
|PQ21|最小必要上下文|§1摘录|PASS|PASS|
|PQ22|第一性原理|§2/3几何积分|PASS|PASS|
|PQ23|任务颗粒度|§2/3分项|PASS|PASS|
|PQ24|关键路径|§2布线优先|PASS|PASS|
|PQ25|模型适配|T0模型|UNVERIFIED|UNVERIFIED|
|PQ26|工程工具适配|T0烟测|UNVERIFIED|UNVERIFIED|
|PQ27|计算资源效率|T0资源|UNVERIFIED|UNVERIFIED|
|PQ28|单层单ZIP交付|§4双清单|PASS|PASS|
|PQ29|授权范围GitHub自动冻结|§4中央归档|PASS|PASS|
|PQ30|实际执行反馈|§4真实回执|PASS|PASS|
|PQ31|核心技术任务及优先级|§2/4优先级|PASS|PASS|
|PQ32|重要任务八项工程要求|§4八项|PASS|PASS|
|PQ33|具体技术突破目标|§2飞线目标|PASS|PASS|
|PQ34|第一性原理及真实规律|§3边界|PASS|PASS|
|PQ35|成熟、先进及替代路线|§2/3工艺及充电备选|PASS|PASS|
|PQ36|研发深度及实际工程制品|§4可编辑|PASS|PASS|
|PQ37|主动根因攻关及有限整改|§4改变假设|PASS|PASS|
|PQ38|真实量化技术验收|§2/3分母反例|PASS|PASS|
|PQ39|管理不挤占研发资源|§4动态比例|PASS|PASS|
|PQ40|技术成果及研发效能衡量|§4五维|PASS|PASS|
