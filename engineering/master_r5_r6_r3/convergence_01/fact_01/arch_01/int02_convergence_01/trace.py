"""Bind completed controls, sources and unchanged technical gates to this stage."""
from stage import *
from guards import REAL_RULES,strict
def bind():
 for name,target in [('s1','VALIDATION_RESULTS.json'),('without','MISSING_PARENT_CONTROL.json')]:
  data=(D/'delivery'/name/'TEST_RECORDS.json').read_bytes()
  strict(data)
  if (D/target).exists():assert (D/target).read_bytes()==data
  else:
   with (D/target).open('xb') as f:f.write(data)
  print('exact test output',target,len(data),sha(data))
 pub=obj('PUBLIC_READS.json')
 details={
 's3':('Espressif ESP32-S3 series v2.2','pp13,16-17,21-22,26,31-33 and FH4R2-only Fig 7-2 p78','FH4R2 quad in-package flash and PSRAM, pin reservations, straps, package profile and EP. No alternate package or mode transfer.'),
 'bq2970':('TI SLUSBU9I Aug 2024','pp3-4 device table and DSE pinout, pp5-6 limits and timers','BQ29700 and 03. Detection windows only at stated conditions. No system-level compliance.'),
 'bq25170':('TI SLUSDJ8A Apr 2021','p3 pins and thermal pad, pp6-7 KISET, regulation and TS thresholds, p14 ISET and VSET Table 7-1, pp16,21 TS','BQ25170DSGR. Limits and typical values kept separate. Low current RC is a recommendation.'),
 'csd85301q2':('TI SLPS521A May 2024','pp1,3 pin topology and Rds, pp9-10 DQK0006B drawing 4221525/A land and stencil','Independent MOSFETs, staged common drain net. Supersedes SLPS489 attribution in S4. Land reference, no assembly approval.'),
 'tlv9022':('TI SNOSDA3H Nov 2025','p4 fig4-4/table4-2, p11 offset, p12 section 5.10 and pp18,25 overdrive','TLV9022DSGR. Dual DSG. 100 mV delay typical only, no max accepted at low overdrive.'),
 'BQ29700DSER':('TI dynamic page at read time','header and package qty / carrier','Lifecycle and packing only, no stock or pricing claim.'),
 'BQ29703DSER':('TI dynamic page at read time','header and package qty / carrier','Lifecycle and packing only, no stock or pricing claim.')}
 assert set(pub)==set(details)
 for k,x in pub.items():
  assert x['result']=='BYTES_READ' and x['http']==200 and re.fullmatch('[0-9a-f]{64}',x['sha256'])
  x['revision'],x['location'],x['scope']=details[k]
 # Exact successful reads reviewed. Dynamic HTML hashes apply to that snapshot only.
 for k,h in {'s3':'2d5a7cb7fd559d8d972bd88db32669c0196d23f22d7afaafb0f63d099b589a3f','bq2970':'011527de4b541f4ce5170c7621b383cb5fcc5e2e01fee9caeaaaaa54cc495e56','bq25170':'90ddfdb38e001e2b528a3b7605acad04ba7bfd36bc5594d27cff002076c7b545','csd85301q2':'d4623adcf700327fae30092d2426a162d1ea57f09841e60c2ca2fdf244c5d449','tlv9022':'0a2409559fef33672a86614153f74034743883581abda8635c04d89879e852bd'}.items():
  assert h==pub[k]['sha256']
 anchors=['contract','draft','review','standard','wbs','prior_contract','state']
 idx=dict(task=task,repository=ad['repo'],trees=ad['remoteTrees'],fixed_input_index='T0.json#/fixed',fixed_input_count=len(pins),fixed_input_keys=list(pins),central=anchors,lock_sha256=sha((D/'T0.json').read_bytes()),read_only_scm_keys=[k for k in pins if pins[k]['commit']==ad['remoteTrees'][3]['commit']],public=pub,origin='URL, timestamp and SHA correspond to actual HTTP bytes. Deterministic transforms consume reviewed data and pinned Git inputs. Public pages may change. No redistribution of PDF or HTML. See RUN_PUB and RUN_VIS.',review='Read technical tables from primary documents. Figure checks via existing bundled Python reader after native shell file policy blocked first attempt. No execution policy change. Text-only excerpts of prior vendor information remain prior evidence.',physical='NOT_RUN',independent_central='PENDING')
 dump('SOURCE_INDEX.json',idx)
 print('fixed',len(pins),'public',len(pub))
def gates():
 previous=doc('s4/SIGNOFF.json')['standing_governance_unchanged']
 groups={'PASS':6,'OPEN':29,'CONDITIONAL':1,'FAIL':1,'BLOCKED':1}
 # These are cross-domain checks, NOT names assigned to the 38 historical gates.
 rules=[
 ('TB6','contract','Each branch peak absolute <10 mA','16 historical failures including forward current','A1.history','FAIL'),
 ('SLOT_PCM','PCB1','Four independent slots with signed compatible charge/PCM and NTC','U10/U25 identity and 1+3 pack','A2.slots','BLOCKED'),
 ('FPC_DET','PCB2','Bilateral signed four-plane mapping and timed safe order','Board pad 5 vs RFQ contact 7 without transformation','A3.sides','WAIT_EVIDENCE'),
 ('G26','contract','At most 41 degC on skin','Unknown local transient impedance','C1.thermal','OPEN'),
 ('M09','s4/SIGNOFF.json','Preserve mechanical gate','Envelope and height chain open','C1.space','FAIL'),
 ('T02','s4/SIGNOFF.json','Preserve thermal gate','No authorized temperature measurements','C1.thermal','OPEN'),
 ('FIRMWARE','contract','No production change, preserve HOLD','No firmware requalification scope','SIGNOFF.negative_scope','NOT_RUN'),
 ('CASH','cash','Full payable <=2000 CNY, target 1500','All eight cases have missing groups','F1.cases','BLOCKED'),
 ('CAM_PRIV','s4/SYSTEM_ICD.json','Lawful consent, visible indication, independent shutdown','No independent rail/clock evidence','A4.privacy','BLOCKED'),
 ('DFM','PCB1','Ordinary through holes, unchanged board and process','Stroked courtyard 0.040 <0.050 and no EP vias','D1.slot','BLOCKED'),
 ('ELECTRICAL','HW','Match actual component, terminal and transient budget','U19 table mismatch and 2-side readings','B1.observability','BLOCKED')]
 rows=[dict(id=i,fixed_source=k,applicability_scope=REAL_RULES[i],constraint=s,counterexample=w,executable_check='validate_stage.py / '+i,evidence=p,status=v)for i,k,s,w,p,v in rules]
 ext=doc('s4/EDA_KNOWLEDGE_REVIEW.json')['structured_knowledge_and_admission_review']['external_rule_inventory']
 assert len(ext['all_30_rule_ids'])==len(set(ext['all_30_rule_ids']))==30
 assert set(REAL_RULES)=={r['id'] for r in rows}
 return dict(task=task,baseline_sources=['contract section 3','wbs.technical_gate','review','s4/SIGNOFF.json','s3/SIGNOFF.json'],previous=previous,gate_count=38,before=groups,after=groups,status_changes=[],pass_scope='Six inherited document or policy passes. The execution contract supplies aggregate counts and named constraints. No invented per-ID allocation or new qualification of 38 gates.',research_coverage_only=rows,catalog_bound_to='guards.py / REAL_RULES. All loaded. No top-k. No production pass. 11 screens do not replace 38 gates.',advisory_knowledge=dict(source='s4/EDA_KNOWLEDGE_REVIEW.json',count=30,scene_counts=ext['by_scene'],id_digest=sha(enc(sorted(ext['all_30_rule_ids']))),admitted_as_mandatory=0),stage='INT-02 REWORK_SCOPED',WBS_points=38,formal=[2,11],formal_pct='18.18%',M09='FAIL',T02='OPEN',D08_B='UNFROZEN',G26_max_degC=41,TB6=dict(per_branch='absolute peak strictly <10 mA',historical_failed=16,total=16,exceptions=[]),power='WAIT_EVIDENCE',active=['OD-367','PP-363'],S0_to_S5='PLAN_ONLY',RFQ='WAIT_SEND 0/5',SNAP_1='BLOCKED',FINAL='NOT_GENERATED',INT_03='NOT_AUTHORIZED',formal_routing_authorized=False,product='NOT FROZEN / NOT FOR FAB',pcb_history_only=dict(footprints=338,segments=86,vias=0,unconnected=815,warnings=189,DRC_this_run='NOT_RUN'),roles={'00':'MASTER ONLY','01':'ISOLATED','02':'HOLD','03':'HOLD','04':'WAIT_PIN','05':'NO_NEW_TASK','06':'READ_ONLY','INFRA':'BLOCKED'},EDA='v3.2.7 production boundary unchanged',PERF_00='CONDITIONAL 0/7. 100x UNPROVEN',constraints=['四电池，双快拆，独立充电，USB-C，眉框 FPC，后头围接口，靠耳麦','外观、镜腿厚度及板框不变。合法隐私、知情同意、可辨识采集状态、独立硬件保护','01005 下限，普通通孔优先，重量 ≤50 g，优化 <40 g，A0 无显示，双目光学另列 6–8 g','单套现金 ≤2000 元，优化 1500 元，耗材 240 与预备 150 各一次'])
def roots():
 central=[
 ('归档覆盖与固定测试集','重复成员、摘要替换和缺同级文件可能误过','C01/C02，实际原件不变，缺依赖退出 3'),
 ('支路判据与批准证据','限值可被改写，测点与窗口任填，大整数异常','C03–05，固定绝对值判据，夹具与实测分离'),
 ('双侧配对','小数截断且中间时序缺失','C06–07，双侧映射与顺序夹具，实物链保持未知'),
 ('强制规则适用性','空清单和缺状态误过','C08–09，独立清单逐项加载，未知阻断'),
 ('原生 FPC 引脚','旧 ICD 将地与未分配脚对调','J_FPC_R2 全 25 脚逐项对比，12 无网，25 为地')]
 more=[
 ('A1 B1','FAIL','同边界连续供电上限与旧负载冲突，16/16 支路失败。两侧合流无法观察四支路。','先由中央及负责人指定测点、时窗、充电适用范围和服务负载。四份草案不替换门禁。只有电芯边界具备后再单独申请四路同步隔离测量。'),
 ('A2 F1','BLOCKED','左右高压保护器属性与量产身份冲突。LP400718 目录无 NTC，端子及 PCM 边界未定。','锁定 2+2 版本、逐槽签认料号与回流路径。索取带极耳与保护版本的 SOA、老化低温 DCIR、NTC、热限和 PCM 时限，再核充电误差、RC 稳定性及独立失效。PACK-149 暂停。'),
 ('A3 S2','WAIT_EVIDENCE','左右转换排线、镜像和时序未知，右尾插座属性与插头重号。','先取四段带基准的配对图，核对异形防呆、接触力、磨耗、最差倾角、全顺序、断电时间和防汗边界。'),
 ('A4','BLOCKED','即使有条件地计入绑带脚，数据线仍不足。独立可见状态与失效关断未证。','先取签认模组数据与 FPC 图、供电电平及隐私失效证明。架构、外观或资源更改只交负责人裁定。不得实现采集。'),
 ('A5 B1','WAIT_EVIDENCE','三组监督器及两组分压身份未解，原生属性、U19 表漂移。低过驱 MAX 与有效电容缺证。','签认参考域、阈值极性、引脚、反馈、料号和同版装配表。需 TLV9022/9032 低过驱双方向最坏时延及 ME44D 的偏压温度老化下限。'),
 ('C1 D1','BLOCKED','庭院缺口、裸露焊盘与散热过孔、普通通孔扇出及双面公差未闭合。重量与皮温只有模型。','先取同版位置与壳体公差、U1 应用焊盘图、四个双管图纸差异裁定和板厂书面普通通孔工艺。独立机械及原生 DFM 检查另批，不扩大板框。'),
 ('F1','BLOCKED','8 种组合无完整含税实付证据。预询尺寸不能代表原生五个 DSG 焊盘。','先对齐物料和封装，确认合法发件账号、收件技术方、披露和范围。下轮仅单独申请审核后的必要询价，不授权下单。')]
 return dict(central=[dict(id='CONV04-GPT-%02d'%i,priority='P1',status='OPEN',topic=n,cause=c,local_candidate=t,need='中央独立复核后由负责人裁定。') for i,(n,c,t) in enumerate(central,1)],dependencies=[dict(scope=i,status=s,cause=c,minimum_authorization_or_evidence=t) for i,s,c,t in more],stop='No new evidence. No further iterations, authority expansion, active variants, approval of drafts or closure. No hypothesis attempted two unsuccessful substantive corrections.',recommendation='INT-02 REWORK_SCOPED. Submit one candidate for independent review. No new task started.')
if __name__=='__main__':
 bind()
 g=gates();r=roots()
 dump('GATE_PRESERVATION_MATRIX.json',g);dump('REMAINING_ROOT_CAUSES.json',r)
 print('preserved counts',g['after'],'stage screens',len(g['research_coverage_only']),'P1 still open',len(r['central']))
