# DEC347 PROMPT-QA V3.0 中央设计自审及复核
合同/入口 822adb7960ae867b70bded85aa31aa64e64bd394 84855dd696e166a276ea014d39876a6ae9f5f0d8。入口强制引用合同。非第三方评审。
初稿沿用338结构 A22 B12 C17 D17 E18=86 REWORK。P0旧父与旧授权易重派→§1更换工程父及任务身份；P1尾板六网与TH四网冲突→§2A分列；P1先布线易返工→先证实接口及替代；P1仅构建日志→强制实际制品；P1四链口径→固定配置及吞吐稳态。均完成设计整改。
V01～08来源、安全、产品、单写、门禁、阻塞、模拟边界、原件保护无设计否决。合同 A8/6/6/5 B5/4/5 C5/5/5/5 D5/5/5/5 E5/5/4/5=98，入口C首项4共97。扣分为历史兼容、工具实跑不确定、入口依赖。各37 PASS、3 UNVERIFIED。CONDITIONAL_T0。
|ID|项|合同|入口|依据|
|---|---|---|---|---|
|PQ01|低效执行|PASS|PASS|2先锁接口|
|PQ02|重复研发|PASS|PASS|1续作|
|PQ03|重复或无关测试|PASS|PASS|2.1影响回归|
|PQ04|多余指令|PASS|PASS|入口单版|
|PQ05|无效中间步骤|PASS|PASS|1一次准入|
|PQ06|技术错误|PASS|PASS|2A分板分母|
|PQ07|真实链接|PASS|PASS|1归档树实读|
|PQ08|固定版本|PASS|PASS|1固定H和父摘要|
|PQ09|工程输入输出|PASS|PASS|4真实制品|
|PQ10|未经核实假设|PASS|PASS|2未证不改|
|PQ11|职责重叠|PASS|PASS|1唯一写者|
|PQ12|文件冲突|PASS|PASS|1独立目录|
|PQ13|无效等待|PASS|PASS|2独立项继续|
|PQ14|循环依赖及错误准入|PASS|PASS|1局部阻塞|
|PQ15|并行效率|PASS|PASS|2单窗穿插|
|PQ16|虚假测试及验收|PASS|PASS|2.1分层|
|PQ17|历史门禁|PASS|PASS|3产品门禁|
|PQ18|未经授权修改|PASS|PASS|1权限|
|PQ19|异常处理及失败回滚|PASS|PASS|4检查点|
|PQ20|真实工程交付及复现证据|PASS|PASS|4原件日志|
|PQ21|最小必要上下文|PASS|PASS|1按缺口补源|
|PQ22|第一性原理|PASS|PASS|3能量吞吐|
|PQ23|任务颗粒度|PASS|PASS|3五包|
|PQ24|关键路径|PASS|PASS|2A关键路径|
|PQ25|模型适配|UNVERIFIED|UNVERIFIED|模型许可待T0|
|PQ26|工程工具适配|UNVERIFIED|UNVERIFIED|工具烟测待T0|
|PQ27|计算资源效率|UNVERIFIED|UNVERIFIED|额度资源待T0|
|PQ28|单层单ZIP交付|PASS|PASS|4单包双清单|
|PQ29|授权范围GitHub自动冻结|PASS|PASS|4中央回读|
|PQ30|实际执行反馈|PASS|PASS|4真实状态|
|PQ31|核心技术任务及优先级|PASS|PASS|2A优先级|
|PQ32|重要任务八项工程要求|PASS|PASS|4八项|
|PQ33|具体技术突破目标|PASS|PASS|2A量化目标|
|PQ34|第一性原理及真实规律|PASS|PASS|3边界误差|
|PQ35|成熟、先进及替代路线|PASS|PASS|2替代对照|
|PQ36|研发深度及实际工程制品|PASS|PASS|2A构建实物文件|
|PQ37|主动根因攻关及有限整改|PASS|PASS|2达标重构|
|PQ38|真实量化技术验收|PASS|PASS|2.1四链|
|PQ39|管理不挤占研发资源|PASS|PASS|4动态配额|
|PQ40|技术成果及研发效能衡量|PASS|PASS|4五维|