from ed import *
guard()
a=prev('SAFETY_AND_INTERFACE_DELTA')['A1']
risks=[
 ('E1','FAIL_HISTORY','四支路每路瞬时绝对值严格小于10 mA','四线同步测量，含闭合、反向、充放电、抖动、拔开、单故障及误差上界。侧和矩阵秩2，不能签认。','是否批准分别定义四种工况及测点时窗，在此之前严格限值不变'),
 ('E1','BLOCKED','四电池，各自充电，2+2是研究映射','电芯全温寿命SOA、DCIR、PCM时限、NTC、低电流补偿与保护身份交叉确认','保留PACK142研究顺序，149的1+3不得代入，4.35 V槽保护须原厂与负责人共同确认'),
 ('I1','BLOCKED','两侧快拆、眉框FPC、后头围、USB-C','四段逐针签字、镜像键位、压缩行程及汗液寿命、插拔故障符合','冻结板端与配偶件及右尾性别，DET不能靠编号推断'),
 ('I1','BLOCKED','合法知情，可辨识、可撤销、默认禁采','全引脚、电平、带宽、独立指示及失效关断须同时可验证','主控及模组接口如需桥或替换，先批准预算与架构'),
 ('F1','WAIT_EVIDENCE','同版UID可追到图纸、采购及所有端子','全引脚网表一致，身份无矛盾，5组历史冲突闭合','不代选未知料'),
 ('P1','BLOCKED','板框外观锁定，普通通孔优先，01005下限，重量≤50g，目标<40g，G26≤41°C','全装配公差，板厂工艺，声孔对位，热和重量原型实证，局部庭院≥0.050mm','结构冻结值、HDI、POFV及工艺改变另批'),
 ('F1','BLOCKED','实际A0现金≤2000，目标1500，含耗材240预备150各一次','数量、损耗、MOQ、加工装配、运税、报价时效及库存证据齐全','RFQ外发另批')]
dump('SAFETY_REQUIREMENTS_MATRIX.json',dict(version=version,approved=a['standing'],retained='16/16 FAIL, M09 FAIL, T02 OPEN, D08-B UNFROZEN, no live tests',draft_only=a['regimes'],criteria={f'DG-RC{i:02}':dict(zip(('owner_work','status','constraint','release_requires','decision'),r)) for i,r in enumerate(risks,1)}))
dump('ARCH_DECISION_DELTA.json',dict(version=version,scope='NOT FROZEN / NOT FOR FAB',primary='OD367 research on partial staging geometry',comparison_only='PP363',architectural_change=False,display='A0 none, final dual optics reserve 6–8g',power_bounds=a['bounds'],columns=['option','function_safety','power_heat','volume_weight_cost','manufacturing_risk','disposition'],options=[
['OD367','现有互锁需四路独立检测，侧和无法区分对流','3.2V同边界四路上限128mW，现模型超出，受压后功耗及结温未签','367实体，条件2636.89元，板间XYZ缺失','非全原生，未知网阻断成板','保留研究，禁签认'],
['PP363','同一门禁，少四实体不解保护和反灌','同一上限，不能用少器件推断节能或低温','条件2660.19元，重量差仅历史模型','封装公差和真实成本仍缺','只读比较'],
['预准入+异步硬降载','先限制非必要负载，保留隐私指示、关断及基本安全，突变仍需硬保护','四到二路时3.2V上限降到64mW，储能只能缓冲有限时间，延迟和偏压电容待证','若加检测支路须重算板面积、质量和现金','需逐路传感误差、单故障隔离和散热验证','仅条件电路模型，拓扑变更另批'],
['现有主控DVP','仅数据就需要8个合法GPIO，隐私互锁另需资源','摄像模组及帧模式未知','无桥增量，不能视为无需排线面积','5脚乐观上界，绑带及PSRAM不可冒用','拒绝当前直连'],
['外部串行桥/缓冲模组','可减并行线但仍要授权、独立供电和时钟切断及关断后清除','缓存延迟、带宽、转换损耗与温升待证','新增器件及互连占地、重量和成本未知','高速回流、电平和固件兼容待证','不实施，需接口裁定'],
['换原生摄像接口主控','可释放GPIO，独立隐私要求保留','峰值和待机均需重测','主板、天线、热和BOM重算','需全链重验证','重大变更待批']],unknown='实际服务功耗、热、量产工艺、整机实重和现金'))
assert not (D/'ecad').exists()
src={}
for k in pins:
 if k.startswith('ec/') and not k.endswith('.net'):
  n='ecad/'+k[3:];out(n,raw(k),'xb');src[n]=pins[k]
needed=set()
for p in prj.glob('*.kicad_*'):
 if p.suffix in ['.kicad_pcb','.kicad_sch']:
  needed.update(re.findall(r'HALO_R6R2:([A-Za-z0-9_.-]+)',p.read_text(encoding='utf8')))
for name in sorted(needed):
 n='footprints/HALO_R6R2.pretty/'+name+'.kicad_mod'
 path='engineering/master_r5_r6_r3/eco_staging_candidate/'+n
 m=git('ls-tree',parent,'--',path).decode()
 if not m:print('MISSING',path);continue
 b=git('cat-file','blob',parent+':'+path);assert m.split()[2]==blob(b)
 src['ecad/'+n]=dict(rev=parent,path=path,blob=blob(b),sha256=sha(b),reason='fp-lib-table + native occurrence');out('ecad/'+n,b,'xb')
print('supplemental R6R2 references',sorted(needed))
import xml.etree.ElementTree as ET
cad={}
for k in pins:
 if k.endswith('.FCStd'):
  b=raw(k)
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   assert z.testzip() is None
   xml=z.read('Document.xml');types=Counter(x.get('type') for x in ET.fromstring(xml).find('Objects') if x.get('type'))
   cad[k]=dict(types=dict(types),sha256=sha(b),hasPython=b'FeaturePython' in xml,embedded_script=[n for n in z.namelist() if n.lower().endswith(('.py','.fcmacro'))])
   print(k,cad[k])
  out('delivery/'+('master' if 'Master' in k else 'old')+'.FCStd',b,'xb')
dump('IMPORT.json',dict(version=version,source=src,mechanical=cad,derived='native .net regenerated, three fixed ones retained as read-only references',models_3d='No models referenced by original boards. Bodies require independent evidence.'))
