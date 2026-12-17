"""Bind G01..G12 and safety functions to real UIDs, using staging pin roles strictly as inherited evidence."""
from screens import *
def block(physical,domains,uids,need,proof):
 names=[]
 for ref in uids.split():
  uid,=[k for k,r in od.items() if r['refdes']==ref]
  assert uid in pp
  op=od[uid];bp=pp[uid]
  names.append(dict(uid=uid,source_part=op['original']['part'],MPN_OD=op['exact_MPN'],MPN_PP=bp['exact_MPN'],scope=op['electrical']['scope']))
 return dict(physical=physical,domains=domains,bindings=names,necessity=need,required_evidence=proof)
blocks={
 'PACK':block('四节独立充电、温度检测、支路关断，快拆后保留双基座。','VBUS_5V → 四个VBAT_SW，电芯返回与NTC','U7 U8 U22 U23 U9 U10 U24 U25 Q1 Q2 Q5 Q6 J_BAT_RB J_BAT_LB','每节独立监控，充电管理不能代替保护。','charge.channels + I06 PACK-HV / PACK-BASE。每槽电压与PCM、终止、欠温/过温及反接按实物签认。'),
 'ISOLATE':block('限反灌、过流与正向浪涌，隔离故障电芯，支持同时拔出。','VBAT_SW → VSYS_SRC_R/L → VSYS','U13 U16 U29 U32 U14 U17 U30 U33 Q3 Q4 Q7 Q8 Q_HP_RB Q_HP_RR Q_HP_LB Q_HP_LR Q_REV_RB Q_REV_RR Q_REV_LB Q_REV_LR Q_OFF_RB Q_OFF_RR Q_OFF_LB Q_OFF_LR U_CMP_R U_CMP_L U_SRV_R U_SRV_L','保留独立硬件失效边界。列出历史通道与新增K2角色，不将两代连接叠加成已建电路。','I03 + Y2 + I11。逐支路时序、双向波形、过驱最大延时、SOA及无固件故障隔离。'),
 'OBS':block('电量可观测，承认单支路电流未必可测。','VSYS_SRC_R/L，I²C及四路ADC','U6 U21 U1 U2','保留带置信度的观测。区分累计电荷、端电压与单体可交付功率。','I03 C2/C3与ADC_VBAT。电量计拓扑、方向、校准、温度老化及换电重置。'),
 'RAIL':block('主电源转换及外部图像设备供电。','VSYS → U4 → 3V3 → U5 → 1V8，历史B路径','U4 U5 C_LOC_R C_LOC_L J_FPC_R1','低压掉压、转换与热损耗不可按理想效率删除。U5输入及使能在历史源同接3V3。','I10 reconciliation + I11 events + I06 C_LOC。实际电容、负载、纹波、欠压、相位、启动同时观测。'),
 'SAFE':block('自主卸载、复位、参考与断言锁存。','VSYS、3V3、HW_SHED_N、SDMODE、监控参考','U12 U19 R_SHED_V1 R_SHED_V2 U38 U39 U40_G12 U41_OPA2333 Q_SHED_DET Q_SHED_R Q_SHED_L','硬件关断不能依赖联网、MCU或可擦写状态。五组冲突未选料。','I02、I06、I11。1.25 V与2.5 V链路及不同阻值不可拼接。确认独立供电、阈值、残压、共因失效和安全默认。'),
 'PORT':block('双侧快拆、入口防湿、USB-C连接与独立充电供电。','VBUS_5V、VSYS、CC、USB D±、DET、WET','J_USB U35 J_TAIL_3 J_TAIL_1 J_POGO_L J_POGO_R U27 U28 U36 U37 D_WET_L D_WET_R','PCB3承载右侧湿检和USB入口。左侧U27在3V3，右侧U36在VSYS。禁止按左右复制电源假设。','ports，I09 RFQ-03。核对插合视图、接地先后、触点回跳、磨损、防湿短路和断电反供。'),
 'CPU':block('时钟、调度、PSRAM、启动及非易失事务。','3V3、VDD_SPI_U1','U1 Y1 U2','保留主控与复位。无线与Flash在主控内部，VSYS音频卸载不能切断它们。','chip，I10、I11 risks。验证时钟切换、复位世代、掉电原子性、RTC锁存。'),
 'RADIO':block('BLE GATT、通知及Wi-Fi上行。','主控3V3、RF_50OHM至天线匹配域','U1 ANT1','音频、通知和图像传输依赖。禁止用占空平均代替任何瞬时准入。','I10 profiles + chip。射频包络、共存、天线净空、断连与重试上界。'),
 'AUDIO':block('双路麦克风、I²S时序、双侧播放。','3V3采集，VSYS功放，I²S经眉框','MK1 MK2 U11 U20 J_SPK_R J_SPK_L J_FPC_R2 J_FPC_L1','本地唤醒与无线流分开。焊盘不构成已购扬声器。','I03 MK1/MK2引脚1分接3V3/GND。需按原厂声道时隙、时钟、回授、掉电静音复验。'),
 'CAM':block('鼻梁图像传感、隐私联锁、帧缓存与JPEG。','1V8、3V3、眉框及PSRAM','J_FPC_R1 J_FPC_R2 U5 U2 U1','外部传感器MPN、数据通道和关断漏电UNKNOWN。隐私条件无效时禁止采集。','ports.camera_names + I10。取得FPC全引脚表、载荷方向、帧同步、遮断与指示反馈。'),
 'INPUT':block('手势、按键、隐私状态、温度与警示。','3V3、I²C及眉框','U3 U2 U1 J_FPC_R1 J_FPC_R2 TH_SKIN_R','BMI270为历史名，精确订货仍缺证。低电量只研究本地操作。','I03 IMU_INT1、BTN_MAIN、PRIVACY_LED_SENSE及皮温。按键事件、温度校准及故障闭锁。'),
 'LINK':block('跨侧数据与供电，局部布置音频和湿检。','VSYS、VBUS、3V3、1V8、I²S、I²C1、ADC及控制','J_FPC_R1 J_FPC_R2 J_FPC_L1','眉框接口冻结。保留回流路径、铰链应变及声孔净空。','ports.left_to_right_same_name + ME.native。配对表、耐弯、压降、串扰及实体间距。')}
mapping=['CPU AUDIO RADIO LINK','CAM CPU RADIO LINK','AUDIO CPU RADIO LINK','CPU RADIO','AUDIO CPU RADIO LINK','CAM CPU RADIO AUDIO LINK','RADIO CPU AUDIO','CAM CPU LINK','INPUT CPU RADIO','CPU RADIO AUDIO','LINK CPU','CAM CPU RADIO','CPU RADIO PORT','SAFE PORT INPUT CPU ISOLATE']
functions=[]
for i,t in enumerate(Z['functions']):
 k=t['id']
 uses=mapping[i].split()
 assert set(uses)<=set(blocks)
 functions.append(dict(id=k,requirement_I10=t['normal_requirement'],role='预研限定，A0不承诺完整视频编码' if k=='G08' else 'A0能力边界，排除在本机交付声明之外' if k in ('G10','G11','G12') else '贯穿全部电量的硬约束' if k.startswith('R-PRIV') else '维护功能，受写入门禁约束' if k=='R-OTA' else '正常模式保留，G03及G07仅A0音频反馈',low_study=t['low_candidate'],critical=t['critical_candidate'],physical_block_ids=uses,reference_profiles=[x['profile'] for x in t['peak_examples']],actual_load=t['actual_all_modes']))
assert [x['id'] for x in functions]==['G%02d'%j for j in range(1,13)]+['R-OTA','R-PRIV / R-SAFE']
assert {x for f in functions for x in f['physical_block_ids']}|{'PACK','ISOLATE','RAIL','SAFE','OBS','PORT'}==set(blocks)
base=dict(common_dependencies=['PACK','ISOLATE','RAIL','SAFE','OBS','PORT'],functions=functions,blocks=blocks,trace='I10.functions in order, I01 (variant,uid), I03.electrical_by_uid. Source strings describe historical roles only. UNKNOWN stays open. An identifier is not an order or an assembled part.',profiles_illustrative_only=Z['profiles_3v3_description_mW_ms_limit'],A0='本地采集与控制、无线链路、音频反馈、图像、隐私及安全必须分别验证。云端或伴侣端的推理、授权、延迟和网络可用性单列。无显示，G10至G12边界不承诺，G08仅预研。低电量动作只作待证策略。临界电量拒绝新负载，安全链持续，不能依靠事后抢写。',engineering_only='调试串口、台架激励、模型光学假负载、日志回放、原生EDA与校验脚本是研发手段。USB-C、充电、安全观测以及获准更新能力仍是产品约束。不从研发工具的删除推导产品节电。')
boards=dict(PCB1='右主板承担U1、射频、U4/U5、双侧监督接口、右侧两槽与音频。高峰和低噪声检测同域，需确认供电返回与热耦合。',PCB2='左板保留近端采音播放、两槽、左侧快拆及湿检。集中回右侧会把模拟长线、故障隔离和负载电流移至活动FPC。',PCB3='右尾板保留USB-C、CC、右快拆、湿检及受控5 V。合板可以去掉板间配对，但不能删除十个已见电气职责。',gauge='历史源U6和U21各跨侧汇流点。只给左右总量时，支路增量(+δ,−δ,0,0)或(0,0,+δ,−δ)不可区分。四端电压不能在内阻、温度与老化未知时唯一恢复各支路瞬态电流。不得以一只总表或两个侧表代替逐支路SOA。')
print('Blocks',len(blocks),'Z0 rows',len(functions),'linked UIDs',len({t['uid'] for b in blocks.values() for t in b['bindings']}))
