# EA04 原厂边界和实物缺口

OD367-EA04-r1，2026-12-15。页码按印刷版。原厂资料只链接。原板的电源、摄像和封装对照继续使用 [EA03 原厂索引](../ce3/sources.md)、[原板门槛](../ce2/slots.json) 和 [PCM 对照](../ce3/margins.csv)。网页可查、可订编码、渠道有货、真品批次和可执行含税报价分别记账。本轮未获渠道和批次保证，未发 RFQ，未复制或分发原厂宏模型、文档和商用库。原理图使用自绘端口，器件代号只表示被研究对象。

## 新增器件核查

|原厂版本和定位|应用约束、占用及证据边界|
|---|---|
|[ADI LTC4126](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc4126.pdf) Rev A pp2–4、8、10|LTC4126EV#TRPBF，2 × 2 mm LQFN，四个裸封装合计 16 mm²，未计焊盘、热焊盘、隔离及无源器件。ACIN 接地，VCC 由直流馈入。EN 只管 DC/DC，PBEN 可悬空，VSEL 低或高对应 4.20 或 4.35 V。禁用转换器后不依赖 ACPR、STAT 指示。表头默认 ACIN=VCC=5 V、BAT=3.8 V，7.5 mA 标称，25°C 为 7–8 mA，带温标一行为 6.5–8.5 mA。E 档保证 0–85°C 结温，负温为设计保证范围。直接 DC 工作方式虽被允许，不能直接把表头测试条件外推至所有压差、故障、复位或瞬态。VREG 两档 4.158–4.242 和 4.306–4.394 V。电流包络上端在 5→3.8 V 的通路耗散 10.2 mW/槽，不含静态及开关损耗。计时 5.1/6/6.9 h，低端电流与早停相乘仅 33.15 mAh，未扣 CV、温停和泄漏。|
|同上 pp3、8 及 NTC 章节|NTC 冷阈 75–78%、热阈 33.4–36.4% VCC，低于 150–250 mV 会禁用温控。短地不能作为禁充手段。BAT 1 µF，OUT 至少 2.2 µF，VCC 另设 2.2 µF 研究值。内置 NTC 与辅助回路分开，TS1 测试偏置、切换交叠、偏置漏电、两路断线、负端漂移及 AUX 去电需要实物校核。|
|[TI BQ2970](https://www.ti.com/lit/ds/symlink/bq2970.pdf) SLUSBU9I pp3–6 及 [CSD85301Q2](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf) SLPS521A pp1、3|保护器脚序 NC、COUT、DOUT、VSS、BAT、V−。00 与 03 的 0–60°C OVP 下界 4.255/4.405 V。UVP 2.8/2.3 V 及 OCD 100/160 mV 的条件不同。两管共漏必须通过铜实现。80 mΩ 是试算值。10 mA 只产生 0.8 mV，无法靠 PCM 的过流阈值保证 TB6。U10/U25 的 03 原生文本与历史身份冲突仍隔离。|
|[TI TPS7A02](https://www.ti.com/lit/ds/symlink/tps7a02.pdf) SBVS277C pp3、5–7|候选 DBV 单路 1.8 V，IN/GND/EN/NC/OUT。额定 200 mA 不能用作限流值。±1.5% 研究角，输出标称 2.2 µF，最低有效值 0.5 µF 另加两只局部 100 nF。有效容量、突发、斜率、启动、环路和偏置实测待补。|
|[TI TPS3431](https://www.ti.com/lit/ds/symlink/tps3431.pdf) SNVSB66A pp3–6，[TPS3840](https://www.ti.com/lit/ds/symlink/tps3840.pdf) SNVSB03E pp4、6|RAW 供电，看门狗预算 19 µA，CWD 10 kΩ、SET1 高，研究窗 170–230 ms。WDO、ENOUT 需上拉，未启用时 WDO 高并不证明健康。PL 试算 2.5 V ±1.5%。使能未稳、看门狗禁用、失电和自检未过必须单独拦截。未选定后缀和外围器件，面积、时序和去电保证未知。|
|[TI TLV7031/2](https://www.ti.com/lit/ds/symlink/tlv7031.pdf) SLVSE13J pp3–4、9，[Murata NCP15](https://www.murata.com/-/media/webrenewal/products/thermistor/ntc/ncp/ncp15.ashx?cvid=20231225010000000000&la=en-us) p2|单路 DCK 非 S 型 1 OUT、2 V−、3 IN+、4 IN−、5 V+，推挽。双路窗口研究每通道 750 nA 只在相应条件下预算。8 mV 加 25 mV 合并考察，不是全共模、全电压保证。NCP15XH103F03RC 的 10 kΩ ±1%、B=3380 K ±1% 仅作两参数反推，31.75–39.44°C 为热敏珠阈值，温差、传热滞后、滞回、开机和皮肤接触热均未验证。两只皮温计不可代替八个电芯温感。|
|[TI TPS22919](https://www.ti.com/lit/ds/symlink/tps22919.pdf) SLVSEN5B p3，[BQ27427](https://www.ti.com/lit/ds/symlink/bq27427.pdf) SLUSEB5B p3|U28/U37 的 IN/GND/ON/NC/QOD/VOUT。QOD 与输出直连时是内部放电路径，不能作为第二个电源输出，符号取无源端并保留接线。ON 不允许浮空。U27/U36 比较器供电掉电但 USB 仍在时缺失硬件低电平保证。U6/U21 的 C3 为 BAT 电源和测量输入，C2 为 SRX 模拟输入，B3 为内部 1.8 V 输出，不能供外部负载。A1 开漏，A2/A3 双向。VDD 去耦标称要求 2.2 µF，板上 4.7 µF 两处身份仍 HOLD。|
|[TI TPS22946](https://www.ti.com/lit/ds/symlink/tps22946.pdf) SLVS984B p5，[REF3312](https://www.ti.com/product/REF3312) DBZ 图 5-1|前者最小档电流下沿 28 mA，排除为 10 mA 唯一屏障。后者沿用已匹配的 AIDBZR 及 IN/OUT/GND。SGM8199A2XC6G/TR 继承 EA03 原厂版本。8 项 MPN 同步均以原板值、OD 号、封装和非争议状态同时相符为前提。实装、供应和库尺寸不由此确认。|

## 行为元件和适用测点

- Rig、Ahead 和 Veto 三张隔离夹具的网络由 KiCad 导出。A/P/H 分别试验有延时的 450 mV/75 Ω 调节、触点后和电池侧 2 × 499 Ω。A 用 5 µs 控制惯性，不能代表真实 IC。H 需要每个电池在裸露接触面以前有独立的两重限流，不能把 R 放在有 80 pF 支路的下游。双向开断在此为理想双向导通电阻和关断泄漏，二极管逐只仿射压降 0.18–0.35 V、斜率 2 Ω，非厂家 PVT 包络。R 负差 1% 且单短时，4.5 V/494.01 Ω = 9.109 mA 仅约束该串联路径。前端寄生、杂散旁路、ESD、二极管恢复、漏电和热失效尚无上界。
- 电芯源 VRB、VRR、VLB、VLR 在 DCIR 和接触电容之前。供电表正号流出，充电表正号流入，TB6 统一取绝对值，等号失败。充电 CC、充电触点、电芯电流不能混用。四槽带电充电与快拆负载不并联求抵消。必须有硬件互斥，未证明时禁止投入。没有更改正式判据。
- 电容和压降角见各 .cir。LDO 5 mA 斜率电流上限、0.8 Ω、0.15 V 余量、控制负载和诊断串阻均为假设。U6/U7、监视故障、WD 失效时刻和部分窗口为行为注入，未实现独立计时器硅模型。主机、录音、射频、拍摄、音频和光学不在保持域。E1 只授予监控域的研究预算，诊断脉冲是可暂停的压力输入。
- 充电保护以 BAT 端电容及两个输入断点模拟。5 V 注入前通过 2 × 560 Ω 预充，约 30 ms 后假设压差合格才闭合。试算的低端路径 0.44+0.08+0.15 Ω，在 10 mA 对应 6.7 mV，不能用固定计时替代实测匹配。Veto 的辅助源在 BAT 足够时先检查温感偏置，再按 DC 跟踪，38%–73% 双窗和再生锁断为功能要求，未裁定比较器、偏置切换器和独立电源。内置 CC/CV、压差、PCM 断点、计时及 BQ 复位均按包络或激励建模。比较 BQ 时只替换电流激励，不能据此推断实际芯片复位尖峰。
