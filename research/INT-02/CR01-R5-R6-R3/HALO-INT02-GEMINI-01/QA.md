# DEC-311 | 2026-12-18 | PROMPT-QA V3.0
中央同一审查者分开评合同和唯一入口，非第三方。依中央父 791328c307ddd58cd0049c494b298f58fd13b41b research/PROMPT-QA/ 下 PROMPT_ENGINEERING_STANDARD_V3.0.md 及 PROMPT_QA_V1.0.md §3，CORE及V1.1。合同 fda40259bde37f84314f66c712eb2cc19b904a9b Blob 671aca230e0a81ae1a34e1d7d7ccb0924e340677，入口 72b4837ec0869dad201ef783bab2b5c7bd96b67c Blob 849d5d26b00737c33118d2d858ddaa2e2c01679b 含固定引用。原表19个加权项，第20保密独立否决不加分。
初案C“一个窗口完成APP、AI、模拟器和低功耗架构研究，独立交付” A8/4/3/3 B4/2/3 C5/4/4/5 D3/3/3/3 E4/3/4/3=71。C01 P1 缺既有软件与协议锁，§1固定S/F及同Blob差异。C02 P0 硬件与数据权限不清，§2隔离及D只做外部反证。C03 P1 缺故障与退出，§3逐包验收§4封存。复评 A8/6/6/5 B5/5/5 C5/5/5/4 D5/5/5/5 E5/5/4/5=98。C4引用多层，E3平台构建可移植性有限。
初案E“Gemini按批准方案做四包，交ZIP” A7/3/3/3 B3/2/3 C5/3/4/5 D3/2/3/3 E3/3/3/3=64。E01 P1 无定版及顺序，改合同URL、Blob与C优先。E02 P0 缺保密和写入边界，改独立私有目录与硬件禁写。E03 P1 模拟和实证混淆、失败无出口，改分列和§4。复评 A8/6/6/5 B5/5/5 C5/5/5/4 D5/5/5/5 E5/5/4/5=98。C4必要禁令复述，E3依赖固定长文读取。初案不发布执行。第20两稿终版保密通过。
联合复核与JOINT-14无共写路径，协议只读、技术对照不替硬件裁决，两独立任务不合包。V01固定输入实读、V02安全判据保持、V03不删功能、V04单写、V05无生产权限、V06分项阻塞、V07证据分层、V08保护历史及私密，两份终稿各无否决。P0/P1设计缺陷已关闭。各37 PASS、3 UNVERIFIED。DESIGN_QUALIFIED / CONDITIONAL_T0。执行环境、工程成果和验收另计。
编号|项目|合同|入口
---|---|---|---
PQ01|低效执行|PASS 缺口增量|PASS 准入直做
PQ02|重复研发|PASS 继承S和F|PASS 已交止
PQ03|重复或无关测试|PASS 按影响回归|PASS 同版核验
PQ04|多余指令|PASS 单表|PASS 唯一合同
PQ05|无效中间步骤|PASS 最小试跑|PASS 只补差异
PQ06|技术错误|PASS 协议Blob同一但目录不同|PASS 锁S与F
PQ07|真实链接|PASS 仓库及固定输入实读|PASS 合同实读
PQ08|固定版本|PASS 父及软件双锁|PASS 合同提交与Blob
PQ09|工程输入输出|PASS 四包原件|PASS §1～4
PQ10|未经核实假设|PASS 未知标记|PASS 禁猜版本
PQ11|职责重叠|PASS 消费端与手机侧|PASS 禁止碰硬件
PQ12|文件冲突|PASS 独立目录|PASS 仅私有区
PQ13|无效等待|PASS 依赖项局部停|PASS 独立项继续
PQ14|循环依赖及错误准入|PASS 最终发布为准|PASS 先验身份
PQ15|并行效率|PASS 构建间隙做D|PASS 单窗顺序
PQ16|虚假测试及验收|PASS 桩与推理分层|PASS 不虚构
PQ17|历史门禁|PASS 冻结条件继承|PASS 完整引用
PQ18|未经授权修改|PASS 无写远端|PASS 明确禁止
PQ19|异常处理及失败回滚|PASS 保存反例和检查点|PASS 保护现场
PQ20|真实工程交付及复现证据|PASS 源码锁与日志|PASS 按指标回归
PQ21|最小必要上下文|PASS 只取必要公开输入|PASS 单链接合同
PQ22|第一性原理|PASS 码率占空与损耗|PASS 手机侧负载
PQ23|任务颗粒度|PASS A至D各自出口|PASS 四包标识
PQ24|关键路径|PASS C先行|PASS 顺序明确
PQ25|模型适配|UNVERIFIED 实际执行器待证|UNVERIFIED 补模型
PQ26|工程工具适配|UNVERIFIED SDK与CLI待证|UNVERIFIED 补工具许可
PQ27|计算资源效率|UNVERIFIED 本地额度资源待证|UNVERIFIED 补资源
PQ28|单层单ZIP交付|PASS 明确排除APK套包|PASS 文件名与§4
PQ29|授权范围GitHub自动冻结|PASS 仅公开治理及本地归档|PASS 禁远传
PQ30|实际执行反馈|PASS 中文实效与状态|PASS 反馈阻塞
PQ31|核心技术任务及优先级|PASS ABC优先D独立|PASS 先C
PQ32|重要任务八项工程要求|PASS §3八项和§4矩阵|PASS 全合同引用
PQ33|具体技术突破目标|PASS 故障注入与撤权|PASS 兼容及合成链
PQ34|第一性原理及真实规律|PASS 功耗测点和时延|PASS 负载边界
PQ35|成熟、先进及替代路线|PASS 三路线和原厂依据|PASS 三线外证
PQ36|研发深度及实际工程制品|PASS 可编辑应用和测试|PASS 增量工程
PQ37|主动根因攻关及有限整改|PASS 两次无改善止损|PASS 保留反例
PQ38|真实量化技术验收|PASS 八类故障与定量分母|PASS 同版回归
PQ39|管理不挤占研发资源|PASS 管理限额指导|PASS 不另派
PQ40|技术成果及研发效能衡量|PASS 五维与真实资源|PASS 回报实效