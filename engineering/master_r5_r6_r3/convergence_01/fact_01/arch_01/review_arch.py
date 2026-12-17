"""One common decision matrix for baselines and counterfactuals. No active concept is created."""
from functional import *
gate=dict(product='A0无显示，四电池，双侧快拆，独立充电，USB-C，眉框FPC，冻结外观。最终双目6–8 g独立。仅OD和PP为现有研究候选。',mass='整机≤50 g，优化<40 g。旧模型已含一次8%余量。',cash='单套A0含座和未装材料≤2000元，优化1500元。耗材240含验证100，预备150，各一次。其余1610/1110。八个组合未取得有效付款依据。',manufacturing='普通通孔优先，01005下限。不得改板框、加厚、改工艺或放松公差。',safety='逐支路绝对峰值严格<10 mA，G26 ≤41°C，独立硬件失效安全、充电保护和隐私贯穿各模式。原38项6/29/1/1/1全部保留。M09 FAIL，T02 OPEN，D08-B未冻。',baseline='PCB338/86/0/815/189。SNAP-1 BLOCKED。FINAL未生成。NOT FROZEN / NOT FOR FAB。',formal_routing_authorized=False)
matrix=[]
def compare(title,decision,functions,steady,peak,protection,fault,geometry,mass,cost,dfm,availability,reliability,reuse,refs,next_gate,baseline=False):
 matrix.append(dict(study=title,existing_candidate=baseline,decision=decision,function_cover=functions,sustained=steady,peak=peak,protection=protection,fault_and_hotplug=fault,area_and_height=geometry,mass=mass,cost=cost,manufacturing=dfm,availability=availability,reliability=reliability,reuse=reuse,evidence=refs,decision_test=next_gate,actual_same_version={k:U for k in ('power_mW','peak_mA','area_available_mm2','stack_margin_mm','mass_g','taxed_cash_CNY','yield','field_failure_rate','delivery_date')},release=False))
for v in V:
 s=stats[v];open_drain=v==V[0]
 case=next(c for c in current_bound if c['variant']==v and c['state']=='referenced_post')
 compare(v,'RETAIN_BASELINE / WAIT_EVIDENCE',
 '保留A0功能目标和当前四节三板边界，功能尚未实证。','Z0 B路径参考，故障前端334.5984 mW，事后端参考'+str(case['archived_terminal_mW'])+' mW。见TB6条件推导。',
 'Z1八组OD电压均失败，正向积分和I²t最大在OD。' if open_drain else 'Z1正向峰值最大在PP。只有旧均值突发反例可对照，禁止沿用OD八组电压结果。',
 '四路保护与双级控制。'+('开漏上拉及掉电时序待证。' if open_drain else '推挽输出去四上拉，钳位、失电回灌及争用待证。'),
 '双拔、回跳、参考失效和触点顺序未闭合。16个支路记录中该候选8个均未过绝对值门禁。',
 str(s['mounts'])+'个贴装位，双比较器本体上界均2.1×2.1×0.8 mm。'+('OD十处高度待核。' if open_drain else '少四个上拉，矩形上界和0.8316 mm²，未证可用面积。无同版定位。'),
 str(s['body_model_mass_g_with_legacy_allowance_once'])+' g历史模型，未称量。',s['Lab_conditional_CNY']+' 元条件估算超限，非下界。','普通通孔、EPAD、反面焊盘及0.040 mm庭院问题未过。','217处精确身份待证，四处NRND，报价缺失。','每节短路、湿检和独立复位需覆盖，寿命与皮温未证。','历史PCB、分板BOM和反例可追溯。42项新增无正式网表，5项冲突。','I01–03,I06–11,Y2,ME','先对齐TB6及保护实证，不能以历史优先级自动胜出。',True)
compare('冻结内研究 · 峰值准入和分段任务','WAIT_EVIDENCE',
 '按键与安全常驻。正常拍照、JPEG缓存、上传和播放按资源预约，连续语音按有界帧队列。不得承诺用离线替代正常联网。','不改四路和三轨。分段会延长唤醒时间，未证降低能耗。','不叠加摄像与大包发送的假设只能减少重合，单个580.8 mW事件已有欠压反例。低电量拒RF、拍摄、写入和新OTA。','准入必须发生在启动前。RF/Flash不能由音频卸载独立切断。硬件保护与锁存不变。','拔出、热、缺样、世代变化使预约失效。已开始的不可中断写须预留完整窗口。','概念不动硬件。帧队列容量、PSRAM余量和时限待测。','无物料删除主张。','无现金节省主张。','全部旧DFM问题保留。','需同版任务与电源测量。','缓冲溢出、重试和时钟重置可破坏时限。','复用设备与Z0准入边界。','I10,I11,ports','只有全部允许事件前缀满足电压、储能、TB6和服务时限才保留。单事件失败或积压无界即淘汰该模式。')
compare('冻结内研究 · 同侧双通道模拟集成','WAIT_EVIDENCE',
 '只比较两侧成对电流感测通道的封装合并。保留四个独立感测、保护、充电及硬件关断。','U13/16、U29/32各由自己的VBAT_SW供电，双通道共电源可能改变故障边界。静耗与损耗未知。','要求单路饱和或掉电时另一通道仍有完整共模、建立时间与输出范围。','独立关断不得经过共享控制器。无法证明失电高阻及故障隔离则淘汰。','一侧插拔或断供可能污染另一测量、经输入回供。','仅若每侧两个单通道可由一个等效双通道覆盖，感测封装4→2。外围、散热及实际净面积未知。','净减重未知。','双通道价、补偿、检测费用未知。','需普通通孔条件、两对Kelvin走线与公差验证。','无已验证的精确双通道MPN，停止选型。','共同基准、地和封装失效是新增共因。','复用分支测点与两侧板职责，不动K2既有双路伺服及比较器。','I03 U13/16/29/32, Y2','先取双通道独立供电或失效隔离证明、输入反向电流和最坏误差界。不得把4→2算作已省BOM。')
compare('冻结内反证 · 单片BQ25120AYFPR统管并直供','ELIMINATE_DIRECT',
 '独立充电要求四个电芯边界，单节接口不覆盖。','SW直流上限300 mA，低于单电源建议500 mA。','未证电池掉压、时延和脉冲。','电源路径管理不提供四组独立隔离。','共因掉电和上电默认值不可忽略。','YFP 25球，0.4 mm节距，0.5 mm最大本体高度。','外围未知。','无真实报价。','扇出和检测未证。','TI该订货号Active，库存未知。','单点故障同时影响充电和主控。','数字配置和上电链需要重验。','screens.pmic','已有必要条件失败，停止直接替换。')
compare('冻结内反证 · 主控射频模块平贴','ELIMINATE_DIRECT',
 'ESP32-S3-MINI-1-N4R2具有匹配的存储容量，不能自动补齐摄像、蓝牙经典或显示。','主控和无线峰值仍在同一供电域。','模块工况不移给裸片。','保留独立保护和隐私控制。','复位、天线及快拆电源行为未知。','短边至少15.2 mm，对PCB1超7.4 mm，厚度至少2.25 mm。','模块质量未知。','无整机报价。','板宽必要条件失败。','原厂列出精确版本，生命周期和现货待证。','天线净空、射频及热路径必须重验。','仅可待批作外部协议替身，不能作整机证明。','screens.module','禁止改板框，终止板载替代。')
compare('结构变更 · 双基座供电，快拆端无储能','WAIT_APPROVAL / NOT_EQUIVALENT',
 '改变四节及快拆供电，失去两节能量贡献和四变二保证。','按PACK-142名义算术142→80 mAh，减少62 mAh。电压不同，不能当作Wh或续航。','双基座承担全部突发，3.2 V下TB6条件上限仍<64 mW。','理论上少两个电芯保护和充电职责，其余隔离不得删除。','少两条带电换电支路，但USB、湿检、接口误接风险仍在。','空间或可释放，尺寸收益未知。','电芯、配重及续航补偿未知。','省料无法冲抵改模和重验成本。','需重验堆叠、触点及热。','无同功能电芯证据。','冗余、寿命和故障续航下降风险。','可复用应用需求及基座测试方法，原供电证据失配。','I06 PACK-142,I11','仅负责人变更约束且同等续航与安全另证后重新评估。不得纳入现选。')
compare('结构变更 · 合并右侧主板和尾板','WAIT_APPROVAL',
 '三板变两板。须保留尾部USB、右快拆、湿检及连接位置。','配对接口可能减少，回流和压降未知。','插拔扰动及RF耦合需重新验证。','不得移除端口局部保护。','板弯、端口机械负荷及液体故障可传播至主板。','仅可假设取消一对10针连接器，铰接与禁布区断面未知。','配对件与加固净重未知。','重布、测试、装配与良率未知。','刚柔、拼板和装配均未准入。','配对座J_TAIL_3精确订货身份仍缺。','插接点减少，弯折应力与整板报废风险增加。','左板功能可沿用，右侧几何、SI、EMC、热与DFM证据失配。','I03 J_TAIL_1/3,ports,ME','先获板架构变更批准，再比较装配路径、USB回流、端口寿命与现金。')
assert [t['study']for t in matrix if t['existing_candidate']]==V

assign={
 'PACK-HV':('P0','电芯厂与05取证，00核槽位','GRP220535/550含PCM与极耳的签认图、反向与重复脉冲SOA、0/25/45/60°C及SOC 100/50/20/5%新旧电芯DCIR，另证实际低温边界。'),
 'PACK-BASE':('P0','电芯厂、05与00','锁定LP400718有无PCM、NTC、外部保护协调、最大允许充电区间、终止、折弯尺寸及同矩阵脉冲恢复。'),
 'TLV9022DSGR':('P0','TI与00','10/20 mV双向过驱、实际共模、拉升阻抗、负载、斜率与全PVT最大延时，含U19与两侧OD，排除U39。'),
 'TLV9032DSGR':('P0','TI与00','同过驱条件下推挽双向最大延时、掉电钳位及争用，关联PP两侧。不得沿用OD或典型值。'),
 'POGO':('P0','00与04核配对，05取原厂图','先核5/7针视图，再取目标8针型号、插拔次序、弹跳分布、力、寿命后电阻及脉冲边界。'),
 'C_LOC':('P0','制造商与05，00核储能','GRM155R61A106ME44D精确后缀的偏压4.20/4.35 V、温度、老化、容差与频率联合下限及ESR/ESL。'),
 'TH-DFM':('P1','04及板厂，05取书证','同一叠层的孔盘、开窗、EPAD、双面背靠、钢网和检测书面能力及有效含税报价。')}
queue=[]
for t in E['items']:
 k=t['id'];priority,owner,need=assign[k]
 queue.append(dict(id=k,priority=priority,responsibility=owner,request_internal_only=need,status='WAIT_EVIDENCE',binding='I06 items/'+k+'/uid_links',trace='I07 public or I07 fixed (inherited numbering only)',source_keys=t['sources']))
assert set(assign)=={q['id'] for q in queue}
queue.extend([
 dict(id='NRND',priority='P1',responsibility='05核生命周期，00核电气，04核封装',request_internal_only='I03 MMDT3906V-7四处共用一次原厂状态、PCN、可供及等价性证明。不得自动选替代。',status='WAIT_EVIDENCE',binding='mechanical.NRND_shared'),
 dict(id='OD_Z10',priority='P1',responsibility='04待授权复核',request_internal_only='I06图纸版次、引脚跨距、焊高与壳体最坏堆叠逐点核对。PP须另取定位，禁止把增高当干涉。',status='WAIT_EVIDENCE',binding='mechanical.OD_X1_height_reviews')])
actions=[
 '中央独立复验候选校验器，并裁定TB6对应的电流测点、绝对值窗口及持续功能要求是否可同时满足。先取得带节点和时间基准的需求对照，门禁保持不变。',
 '00仅在获准后核对Pogo配对图、三类电芯槽位、五项冲突、摄像数据路径与隐私安全默认。按证据队列索取能改变判断的最少原厂条件。05本轮只读，不发询价。',
 '具备独立环境及授权后按MVP分层核对。缺乏新边界时停止电源重跑、重复抄录730行、无报价重估、机械挪件和备选拓扑扩张。所有工程实施另批。']
conflict_ids=[r['id']for r in doc(2)['groups']]
review=dict(task='HALO-ARCH-01',contract='I14',central_review='I15',phase='RESEARCH_ONLY / WAIT_EVIDENCE',limitations=gate,
 conclusion='现有OD和PP只保留为对照。优先核实同一测点下的功率可行性、配对编号和图像数据通路。冻结内分段准入或感测集成需新证据。当前没有可直接替换或新增的工程方案。',
 A1=dict(defect='CONV01-GPT-FACT-01 P1 OPEN',cause='逐行哈希没有约束汇总及授权语义。旧程序只核对历史分类和当前缺名数，未绑定全部汇总。',repair='冻结TASK及完整SCOPE，索引和冲突原始摘要锁定。旧逐行拒绝先执行，批准必须均为布尔false且计数等于零。双候选严格键集、类型与数值相等。',definitions='I01 + 固定build.py。按design_qty分板统计1与0，0类无记录的PCB3键省略。历史缺名按history_unconfirmed及分类，当前缺名仅贴装UNKNOWN。来源按uid命中I03.crosscheck=MATCH。三轴按贴装且本体上界均已知，参数变化按EXCHANGE_PARAMETER_DELTA。来源绑定继续使用每行规范化SHA256。汇总没有新增字段。',definition_gaps=[],replay='VALIDATION_RESULTS.json',candidate_only=True),
 function_map=base,board_partition=boards,inventory=struct,charge=charge,ports=ports,power=power,mechanical=mechanical,screens=screens,
 comparison_matrix=matrix,conflicts_still_open=conflict_ids,RFQ='I09 WAIT_SEND, 0 sent. No new contact or disclosure.',cost='I08 8/8 BLOCKED, payable UNKNOWN. PACK-142和149分别核算。Lab和AXI互斥。条件估算不作下界。',evidence_queue=queue,next_minimum=actions)
# Source records name the exact level of each assertion. Never re-label a catalogue value as a HALO limit.
probe=obj('DOCUMENT_PROBES.json')
def document(k,part,rev,pages,grade,claim,life):
 t=probe[k];assert len(t['raw_sha256'])==64
 return dict(part=part,edition=rev,pages=pages,evidence=grade,applies=claim,lifecycle=life,url=t['url'],sha256=t['raw_sha256'],log='DOCUMENT_PROBES.json/'+k,HALO_guarantee=U)
docs={
 'charger':document('charger','BQ25170DSGR','SLUSDJ8A',[3,4,6,14,28],'Pin table, recommended conditions, min/typ/max & setting table','Only I03 charger string and matching resistor nets. KISET and voltage accuracy conditions in charge. Sub-50 mA RC recommendation is not a guaranteed instability.','Active listed, see lifecycle_C. No order evidence.'),
 'pmic':document('pmic','BQ25120AYFPR','SLUSD08A, outline YFP0025 4225306/A',[1,4,6,9,41,42,65,68],'Published operating limits and package drawing','Single battery port, 300 mA SW DC, 100 mA LS/LDO, SW selectable to 3.3 V, default 1.8 V per TI product description. Does not qualify a 3.3 V startup.','Active listed, see lifecycle_P. Supply UNKNOWN.'),
 'module':document('module','ESP32-S3-MINI-1-N4R2','v1.7',[3,9,10,28,42,45],'Variant table, dimensional tolerance and example operating current','4 MB Quad Flash + 2 MB Quad PSRAM. Internal antenna. Table current at 25°C and 3.3 V on module is not a bare-chip guaranteed maximum. Geometry screen excludes external-antenna variant.','Exact ordering variant listed. Orderability, lifecycle and PCN UNKNOWN.'),
 'chip':document('chip','ESP32-S3FH4R2','v2.2',[13,16,17,22,64,66,67],'Variant identity, pin functions, supply recommendation and operating data','Table 5-2 footnote 4 single supply ≥500 mA recommended, main 3V3 pins 3.0..3.6 V. Not a measured current or acceptable design margin. 25°C 3.3 V radio data not PVT MAX.','Listed in comparison table. No lifecycle guarantee or confirmed stock.'),
 'eda':obj('EDA_DOCUMENT.json')}
for k in ['lifecycle_P','lifecycle_C']:
 t=probe[k]
 assert t['active_label'] and t['exact']
 docs[k]=dict(url=t['url'],sha256=t['raw_sha256'],date=t['date'],locator='TI exact orderable part status',evidence='Publication status only, no price, stock, availability period or PCN guarantee.')
idx=dict(task='HALO-ARCH-01',fixed={'I%02d'%k:{**r,'url':'https://github.com/'+ad['repo']+'/blob/'+r['commit']+'/'+r['path']}for k,r in pins.items()},command_key='ADMISSION.json commands, zero based. Exact additional path reads pinned below.',additional=extra,aliases={'Y2':'Y2_K2_EXCHANGE_CONTRACT.json','ME':'Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json'},new_primary=docs,companion='TABLE_READS.json records matching input and page render digests. No manufacturer raw PDF redistribution. Charger uses the indexed SLUSDJ8A binary. Other hashes are GET bytes at probe time.',web_crosschecks=['TI official charger and PMIC datasheets, product/BQ25120A and order status','Espressif official S3 and MINI-1 documentation','KiCad 9.0 CLI reference pcb drc, sch erc via official page reader. Native HTTP 403, hash UNKNOWN.'],reuse='I06/I07 use their own prior identifiers I12 and I13. Resolve those via I07.fixed, never this list. No repeated vendor search of seven inherited gaps. No prior indexed document becomes a new independent verification.',levels=['I01–03 fixed candidate identities and staging sources, not as-built','I06–09 inherited scoped device/vendor evidence','I10–11 archived model or estimates only','ME native witnesses historical only','New primary limits, calculations and design hypotheses separately labelled. Independent and physical NOT_RUN.'],nrnd=dict(**I['sources'][I['part_index']['MMDT3906V-7']['source']],level='I03 GL-106 Rev252 p243, manufacturer listing only. Previous direct HTTP 403.'))
if __name__=='__main__':
 dump('ARCH_01_REVIEW.json',review);dump('SOURCE_INDEX.json',idx)
 print('Matrix rows',len(matrix),'active',V,'fixed sources',len(pins),'additional',len(extra),'open evidence tasks',len(queue))
