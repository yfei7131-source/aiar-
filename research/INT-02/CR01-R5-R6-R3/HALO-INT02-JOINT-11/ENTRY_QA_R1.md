# JOINT-11 PROMPT-QA V3.0 | 2026-12-18
中央同一审查者分开评估，非外部评委。合同 6686e03f9bd01b4b3bb24cd285276827dcaacf37 / 67a326aae2f36bfa17e0d3bf1e602fddca503374。入口为同提交本报告旁CODEX_R1.txt，按实际引用合同评执行完整性。V1 §3五维20项按原顺序，40项不重复加分。
合同初稿 A8/4/6/5 B5/5/4 C5/5/5/4 D5/5/3/5 E5/3/4/4 = 90（否决）；复评 A8/6/6/5 B5/5/5 C5/5/5/4 D5/5/5/5 E5/5/4/5 = 98。
入口初稿「00 MASTER Codex，执行JOINT-11，读取main同目录合同，核实环境后开展六包并交付」 A8/5/4/4 B5/2/5 C5/5/4/4 D5/4/4/3 E5/3/4/4 = 83；R1 A8/6/6/5 B5/5/5 C5/5/5/4 D5/5/5/5 E5/5/4/5 = 98。两份末版C4扣1为委托链/必要安全复述，E3扣1为异版EDA诊断与对象映射需现场核实。
Q11-01 P0 合同“候选PCB允许受控同步及布局调整”未限定铜网副作用，V08风险，改UUID/旧哈希白名单与隔离板，锁几何及归属。Q11-02 P1 “未知写UNKNOWN”缺漂移退出，补身份、权限、父及防重启，限定T0来源。Q11-03 P1 入口“main同目录”会漂移，改固定链接和双哈希。Q11-04 P1 “开展六包”缺防重与依赖，显式保护、一次T0及顺序。均完成文本整改，实施待证。
末版合同/入口 V01固定来源、V02不放宽安全、V03产品继承、V04单写、V05无放行、V06局部停止、V07模型实测分列、V08保护历史及铜层，均未触发。设计合格，运行CONDITIONAL_T0。各37 PASS，3 UNVERIFIED。
编号|检查|合同证据|入口证据|合同/入口
---|---|---|---|---
PQ01|低效|一次T0|只调用一次|PASS/PASS
PQ02|重复研发|继承10|先查同轮|PASS/PASS
PQ03|重复测试|差量回归|仅必要输入|PASS/PASS
PQ04|冗余|六包单列|只复述关键禁令|PASS/PASS
PQ05|中间步骤|准入直达|直接执行|PASS/PASS
PQ06|技术判断|峰窗与周期分判|绑定§2|PASS/PASS
PQ07|链接|仓库和固定树|固定合同URL|PASS/PASS
PQ08|版本|16 Blob和双树|合同Blob与工程父|PASS/PASS
PQ09|输入输出|六包原件|引用§2/3|PASS/PASS
PQ10|假设|未知单列|先验身份|PASS/PASS
PQ11|职责|单写|单窗口|PASS/PASS
PQ12|文件冲突|白名单和隔离板|引用§1|PASS/PASS
PQ13|无效等待|独立继续|D/E先行|PASS/PASS
PQ14|依赖|A/B给C|明示依赖|PASS/PASS
PQ15|并行效率|D/E可独立|不增写入者|PASS/PASS
PQ16|虚假验收|六态|等中央|PASS/PASS
PQ17|历史门禁|继承278|绑定合同|PASS/PASS
PQ18|授权|铜几何及归属不动|禁改铜|PASS/PASS
PQ19|异常|局部退出|漂移停写|PASS/PASS
PQ20|复现|命令原件|保留失败|PASS/PASS
PQ21|上下文|同树按需|限必要输入|PASS/PASS
PQ22|第一性原理|循环能量|§2 A|PASS/PASS
PQ23|粒度|六项可退出|§2|PASS/PASS
PQ24|关键路径|供能器件及图板|D/E独立|PASS/PASS
PQ25|模型适配|真实身份及模型|待T0|UNVERIFIED/UNVERIFIED
PQ26|工具适配|原生试跑|待T0|UNVERIFIED/UNVERIFIED
PQ27|资源效率|额度及计算资源|待T0|UNVERIFIED/UNVERIFIED
PQ28|双层交付|三成员独立摘要|§3|PASS/PASS
PQ29|自动同步|快进C/A四态|实际回读|PASS/PASS
PQ30|真实反馈|T0和净改善|回报原件|PASS/PASS
PQ31|核心优先|五P0一P1|§2|PASS/PASS
PQ32|八项要求|逐行八字段|固定引用|PASS/PASS
PQ33|突破目标|44及25/159|净改善|PASS/PASS
PQ34|真实规律|能量及峰值|§2 A/B|PASS/PASS
PQ35|替代路线|卸载调度及M4|§2 A/E|PASS/PASS
PQ36|工程深度|图板波形CAD|§2|PASS/PASS
PQ37|有限整改|同根因两次|§3|PASS/PASS
PQ38|量化验收|同版差分负控|F汇总|PASS/PASS
PQ39|管理开销|复用矩阵动态比例|单入口|PASS/PASS
PQ40|效能|CORE §11实际分母|报净改善|PASS/PASS