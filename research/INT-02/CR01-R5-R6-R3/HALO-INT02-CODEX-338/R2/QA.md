# DEC-338 R2｜PROMPT-QA V3.0 全量复评
基线 21bf0c16cd41d686e9a10db78d9e7565d7ee83fe 的R1、STATE整机补充段及聊天长入口。中央设计自审及复核，非第三方评审。合同 ec89c894360d845118186824de27b57003c1179d，入口 80ce8ac9babc52d7f452d8de80b3d27aa574fcc3。按入口强制引用的完整执行上下文判定。
本次对补充后的组合重新打分，不沿用历史R1独立分数。原组合 A24 B13 C16 D18 E18=89，REWORK。原主要扣分为入口分散、版本竞态、证据失效和异常出口不明确。
- D1 P1 “最新STATE+R1+聊天”可能跨版本，改为同一H和三Blob、R2单入口。
- D2 P2 重述全部工作和重复预检浪费上下文，改为入口引用、一次准入、按影响复验。
- D3 P1 “必须全部完成”缺统一判据，改为配置ID、事件时基、四链首断点和分层验收，防止跨版本拼接与物理假通过。
- D4 P1 “直接取包”遇到主包缺失、辅助材料缺失或不可写时动作不清，分开处理，禁止旧版顶替。
- D5 P1 运行中切版可能重派，R1只允许原写者安全点续作，已交退出。
上述设计问题已整改。V01真实引用、V02技术安全、V03产品、V04单写、V05权限、V06阻塞、V07实证、V08数据保护未发现设计否决。设计P0及阻断P1均0，不代表工程缺陷关闭。
R2合同 A8/6/6/5 B5/4/5 C5/5/5/5 D5/5/5/5 E5/5/4/5=98；入口C首项4其余同=97。扣分为历史源兼容、环境差异及入口依赖远程全文。各37 PASS、3 UNVERIFIED。DESIGN_QUALIFIED / CONDITIONAL_T0，未确认提交或运行。
|编号|核查|原组合|合同|入口|证据或剩余条件|
|---|---|---|---|---|---|
|PQ01|低效执行|PASS|PASS|PASS|§2 先六网及最短链|
|PQ02|重复研发|PASS|PASS|PASS|§1 同源续作不重复派发|
|PQ03|重复或无关测试|REWORK|PASS|PASS|§2.1 按变更失效范围回归，末次全链|
|PQ04|多余指令|REWORK|PASS|PASS|入口只引用R2，四链集中到§2.1|
|PQ05|无效中间步骤|REWORK|PASS|PASS|§1 一次固定提交和准入|
|PQ06|技术错误|PASS|PASS|PASS|§3A 分开统计图板、DRC及未连|
|PQ07|真实链接|PASS|PASS|PASS|§1 已读主仓及归档9个分片对象|
|PQ08|固定版本|REWORK|PASS|PASS|§1 H与三个Blob，工程双摘要|
|PQ09|工程输入输出|PASS|PASS|PASS|§1源文件及§4可编辑输出|
|PQ10|未经核实假设|PASS|PASS|PASS|§1 缺ICD禁止猜测|
|PQ11|职责重叠|PASS|PASS|PASS|§1 原写者临时独占|
|PQ12|文件冲突|PASS|PASS|PASS|§1 只读父与副本隔离|
|PQ13|无效等待|REWORK|PASS|PASS|§1 主包缺失不阻塞独立项|
|PQ14|循环依赖及错误准入|REWORK|PASS|PASS|§1 无写区仅报阻塞|
|PQ15|并行效率|PASS|PASS|PASS|§2 单窗依赖调度|
|PQ16|虚假测试及验收|REWORK|PASS|PASS|§2.1 模拟与实物分层|
|PQ17|历史门禁|PASS|PASS|PASS|§3B/C 分工况及重量热边界|
|PQ18|未经授权修改|PASS|PASS|PASS|§1 数字副本权限|
|PQ19|异常处理及失败回滚|PASS|PASS|PASS|§4 检查点及退化回滚|
|PQ20|真实工程交付及复现证据|REWORK|PASS|PASS|§2.1 首断点及§4原件|
|PQ21|最小必要上下文|REWORK|PASS|PASS|§1 只取所需历史差异|
|PQ22|第一性原理|PASS|PASS|PASS|§3B 积分及储能首尾|
|PQ23|任务颗粒度|PASS|PASS|PASS|§3 A～E逐项验收|
|PQ24|关键路径|PASS|PASS|PASS|§2 优先级与先后关系|
|PQ25|模型适配|UNVERIFIED|UNVERIFIED|UNVERIFIED|模型身份及隔离能力待T0|
|PQ26|工程工具适配|UNVERIFIED|UNVERIFIED|UNVERIFIED|工具版本许可与烟测待T0|
|PQ27|计算资源效率|UNVERIFIED|UNVERIFIED|UNVERIFIED|真实额度资源待T0|
|PQ28|单层单ZIP交付|PASS|PASS|PASS|§4 单包清单自引用排除|
|PQ29|授权范围GitHub自动冻结|PASS|PASS|PASS|§4 中央增量归档回读及失败态|
|PQ30|实际执行反馈|REWORK|PASS|PASS|§2.1 事件与四态反馈|
|PQ31|核心技术任务及优先级|PASS|PASS|PASS|§2 首链、六网及A～E|
|PQ32|重要任务八项工程要求|PASS|PASS|PASS|§3逐包与§4八项|
|PQ33|具体技术突破目标|PASS|PASS|PASS|§3A 17/17及三板目标|
|PQ34|第一性原理及真实规律|PASS|PASS|PASS|§2.1 时基误差和§3工况|
|PQ35|成熟、先进及替代路线|PASS|PASS|PASS|§2 成熟替代最小证明|
|PQ36|研发深度及实际工程制品|PASS|PASS|PASS|§3 CAD、EDA、软件和原始证据|
|PQ37|主动根因攻关及有限整改|PASS|PASS|PASS|§2、4 不达标不重构及停止条件|
|PQ38|真实量化技术验收|REWORK|PASS|PASS|§2.1 同配置四链与否决条件|
|PQ39|管理不挤占研发资源|PASS|PASS|PASS|§4 动态资源及合并交付|
|PQ40|技术成果及研发效能衡量|PASS|PASS|PASS|§4 五维、原始分母及未知|