"""Write the local candidate checkpoint. Git evidence lives in the transport receipt only."""
from stage import *
def build():
 led=[]
 def add(taskid,deps,inputs,outputs,logs,scope_desc,criterion,finding,state):
  inp=inputs.split();files=outputs.split();rec=logs.split()
  assert set(deps.split())<={t['id'] for t in led} and set(inp)<=set(pins)
  assert all((D/f).stat().st_size>0 for f in files)
  ll=['RUN_'+k+'.json' for k in rec] if rec else ['T0.json']
  assert all((D/f).is_file() for f in ll)
  led.append(dict(id=taskid,depends_on=deps.split(),fixed_keys=inp,artifacts=files,logs=ll,work=scope_desc,check=criterion,observed=finding,execution='RAN_SCOPED',disposition=state,resume='不重复执行。仅按新证据、受影响范围和后续授权续作。'))
 add('T0','','contract draft state prior_contract standard wbs review','T0.json t0.py stage.py','','锁定树、权限、固定输入、历史原件和本地资源。','固定父、授权目录、分支、只读依赖、可用工具与动作范围一致。','52 个固定对象，73 条准入命令。模型细分、配额和计费未知。','PASS_SCOPED')
 add('S1','T0','s4/candidate_validators.py s4/scripts/test_safety_icd_01_candidates.py s4/run_all_safety_icd_01_verify.py s4/VALIDATION_RESULTS.json s4/EDA_KNOWLEDGE_REVIEW.json s4/MANIFEST.json s3/MANIFEST.json review','guards.py regression.py VALIDATION_RESULTS.json MISSING_PARENT_CONTROL.json','S1 DEP','修复归档校验、固定测试集、TB6、Pogo、强制规则。','18 个固定 ID 对齐，反例无误过，原件前后散列一致，缺依赖退出非零。','18/18。9 个重建反例与 46 个附加控制符合预期。缺依赖 17 PASS，1 NOT_RUN，退出 3。','LOCAL_CONTROLS_PASS_CENTRAL_OPEN')
 add('S2','T0','PCB1 PCB2 PCB3 HW s4/SYSTEM_ICD.json review','native.py NATIVE_READBACK.json','S2','解析指定三板原生文件、75 个眉框引脚及接口表。','核对固定原生哈希、逐针网络、尾接口和 R2 特定位置。','R2 第 12 脚无网，第 25 脚为地。U19 旧表 6 处差异，V 再核全部 75 脚。','LOCAL_READBACK_OK_CENTRAL_OPEN')
 add('A1','T0','s4/SAFETY_CONTRACT_DRAFT.json s3/REQ_TRACE.json s3/POWER_FEASIBILITY.json ARCH evidence','safety.py SAFETY_AND_INTERFACE_DELTA.json','A12','分四类时窗、测点和不确定度，计算供电、储能与峰值必要条件。','不放宽现行判据，保留 16/16 失败，只提出测量需求。','电流积分矩与支路峰值相容，16 条独立按同一历史记录的矩下界均超限。四份草案待定。','FAIL_HISTORY_WAIT_EVIDENCE')
 add('A2','A1 S2','PCB1 PCB2 PCB3 ARCH s4/VENDOR_EVIDENCE.json evidence eindex BOM','safety.py SAFETY_AND_INTERFACE_DELTA.json public_reads.py PUBLIC_READS.json pages.py review_pages.py read_pdf.ps1','PUB A12 PAGES VIS','核实四槽分配、充电区间、保护时限、温度和原厂限制。','分开端子、开关、PCM 及充电节点，核对料号、容差和缺证。','RR/LR 两套保护身份不一致。PACK-142 优先未冻，PACK-149 仍冲突。阅图首路径受策略限制，改用内置只读库成功。','BLOCKED')
 add('A3','S2','PCB1 PCB2 PCB3 HW evidence rfq s4/SYSTEM_ICD.json','interfaces.py INTERFACE_BUDGET.json','A34','左右各八位四段映射、镜像歧义、接触顺序及偏斜余量。','不按编号推定物理连通，检验最坏方向及剩余量。','板端确认。缺软排、插头、目标和力行程签认。2° 为条件反例。','WAIT_EVIDENCE')
 add('A4','S2','BOM PCB1 HW s4/SYSTEM_ICD.json','interfaces.py INTERFACE_BUDGET.json PUBLIC_READS.json','PUB A34 VIS','审查 DVP、存储与绑带复用、供电、时钟和隐私失效。','区分焊盘和合法 GPIO，撤销及任一故障要求独立关断。','8 位数据最乐观仍缺 3 脚。4096 种抽象状态仅做需求核对，未采集。','BLOCKED')
 add('A5','S2 A2','FACT conflicts factsources ARCH PCB1 PCB2 PCB3 BOM HW','facts.py FACT_DELTA.json','A5 VIS','统一复合键并集中核对五个遗留组和相关原生属性。','原账本 730 条不变，索引到每个差量，两候选分开。','322 组焊盘网络多重集一致，34 个 UID、68 个同版差量链接。19 个属性疑点待签认。','WAIT_EVIDENCE')
 add('B1','A1 A2 A3 A4 A5','PCB1 PCB2 PCB3 HW ARCH conflicts s4/SYSTEM_ICD.json','digital.py DIGITAL_FEASIBILITY.json','BCD','复核合流观测秩、带反馈分压、充电 TS 极限。','给出不同峰值同读数反例，按资料适用温区计算，不补造 MAX。','两组 12 mA 侧读数可同时对应 6 mA 或 11 mA 支路峰值。门限只有条件区间。','WAIT_EVIDENCE')
 add('C1','A2 A3 A4 A5','FACT ARCH PCB1 PCB2 PCB3','digital.py DIGITAL_FEASIBILITY.json','BCD','核查分板三轴覆盖、重量余量、空间与热预算。','既有质量余量只计一次，保留缺失实体、温度与包络。','两方案各有 273 个贴装位缺完整三轴上限。皮温与总重无实测。','BLOCKED')
 add('D1','A2 A5 S2','FACT ARCH PCB1 PCB2 PCB3 evidence','digital.py DIGITAL_FEASIBILITY.json','VIS BCD','庭院、实际焊盘、热通道、钢网和普通通孔分档。','按板面和线宽计距，对比手册，孔径口径独立。','12741 对矩形筛查，53 对低于 0.05 mm。四个双管与推荐图不同，充电器 EP 无过孔。','BLOCKED')
 add('F1','A2 A3 A5 D1','FACT cash rfq evidence eindex BOM ARCH','cost.py COST_EVIDENCE_DELTA.json','F1 PUB','核对采购分组、包装、同版现金差量和审核文字。','8 个组合不混用，不把目录价当实付，询价不发。','两方案均 243 板级分组。实际现金未知，240/150 各一次。','BLOCKED')
 add('V','S1 S2 A1 A2 A3 A4 A5 B1 C1 D1 F1','contract standard review wbs HW s4/SIGNOFF.json s3/SIGNOFF.json','trace.py validate_stage.py SOURCE_INDEX.json GATE_PRESERVATION_MATRIX.json REMAINING_ROOT_CAUSES.json JOINT_VALIDATION.json','TRACE V','跨组证据等级、反例、身份闭合与退出判定。','记录每项真实状态，中央缺陷不关闭，门禁和进度不变。','42 项局部一致性检查成立。旧 ICD 共 8 个分配状态差异，786 种不同网络交换被拒绝。','REWORK_SCOPED')
 assert len(set(x['id'] for x in led))==len(led)==13
 ts=now();duration=(datetime.datetime.fromisoformat(ts)-datetime.datetime.fromisoformat(ad['start'])).total_seconds()
 logs={f.name:{k:r[k] for k in ['start','rc','elapsed_s','source_sha256']} for f in sorted(D.glob('RUN_*.json')) if (r:=obj(f))}
 assert {n for x in led for n in x['logs']}==set(logs)|{'T0.json'}
 return dict(task=task,actor='00 MASTER single Codex window',decision='DEC-191',base=parent,branch=branch,scope=scope,checkpoint_utc=ts,first_T0_utc=ad['start'],elapsed_wall_including_interruption_s=round(duration,3),cost_telemetry=dict(active_engineering_s=U,wait_s=U,rework_s=U,tokens=U,remaining_quota=U,cost=U,performance_factor=U),environment_record='T0.json',model=ad['PQ']['model'],runner_time_basis='UTC host log. Discontinuous session. Per-command elapsed times from monotonic clock. Shared commands counted once. No inferred speedup.',inputs='T0.json#/fixed. Includes both complete sibling trees.',runs=logs,groups=led,transport='After ledger use RUN_LEDGER.json and outer DELIVERY_RECEIPT.json only. On resume inspect delivery/CHECKPOINT.json plus actual branch, GitHub comparison and archive. Do not reissue completed jobs.')
if __name__=='__main__':
 guard()
 v=obj('JOINT_VALIDATION.json')
 assert obj('RUN_V.json')['rc']==0 and v['count']==len(v['checks'])==42 and all(x['status']=='PASS'for x in v['checks'])
 ledger=build()
 dump('STAGE_TASK_LEDGER.json',ledger)
 sign=dict(task=task,decision='DEC-191',owner='00 MASTER',time_utc=now(),branch=branch,parent=parent,scope=scope,candidate='RESEARCH_CANDIDATE_ONLY',execution='12 scoped groups ran after T0. No technical signoff.',review='PENDING_INDEPENDENT_CENTRAL',formal_defects_closed=[],formal_product_frozen=False,official_progress_change=0,gate_change=0,stage_exit='REWORK_SCOPED',verdict='NOT FROZEN / NOT FOR FAB',SNAP_1='BLOCKED',FINAL='NOT_GENERATED',new_active_variants=[],tests=dict(original_pass=18,central_mutations_rejected=9,other_controls=46,withheld_parent=v['S1']['withheld_parent'],local_invariants=v['count'],additional_FPC_swaps=v['new_S2_different_net_swap_rejections'],physical='NOT_RUN',native_CAD='NOT_RUN',new_SPICE='NOT_RUN',release=False),negative_scope='No production firmware or PCB changes, schematic implementation, isolation CAD, RFQ transmission, order, payment, fee authorization, fabrication, live test, external deployment, PR or role restoration. Public component information reads only. Candidate Git actions evidenced after freeze.',evidence=['STAGE_TASK_LEDGER.json','JOINT_VALIDATION.json','REMAINING_ROOT_CAUSES.json','GATE_PRESERVATION_MATRIX.json'],transport='Actual final Git and archive binding lives only in external DELIVERY_RECEIPT.json')
 dump('SIGNOFF.json',sign)
 print('unique records',len(ledger['groups']),'pre-ledger captured runs',len(ledger['runs']),'candidate',sign['stage_exit'],'release',sign['tests']['release'])
