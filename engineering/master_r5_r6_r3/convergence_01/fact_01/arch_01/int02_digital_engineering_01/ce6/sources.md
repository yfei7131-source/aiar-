# CR06 原厂依据与模型适用范围

各页为纸面页码。仅链接公开规格，不分发原厂 PDF、商用模型或工具包。角色表以 ECO.json 的库位号和应用模式为准。相同订货号文本不构成器件认证。

|本版对象|原厂材料与定位|用于本轮的事实及适用边界|
|---|---|---|
|Q_REV 四槽|[onsemi NTS4101P/D](https://www.onsemi.com/pdf/datasheet/nts4101p-d.pdf) Rev 4，2026-01，p1|SC70 G1 S2 D3，D→S 体二极管。T1G 订货行与停产的 T1 要分开。外形约 2×2 mm，静耗不可由门极电流代替。未取得实货报价。|
|D_SUP 四槽|[Diodes BAT54CT](https://www.diodes.com/datasheet/download/BAT54T.pdf) DS30259 Rev17-2，p1|SOT523 双阳极、共阴极，单颗约 0.002g。不得重复加到已有质量模型。D_SUP_RR/LR 库差异仍需图纸核实。|
|Q1/2/5/6|[TI CSD85301Q2](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf) SLPS521A，p1 顶视图|1S1、2G1、3D2、4S2、5G2、6D1，双管共漏来自外部网络。2×2 mm，3.8V 栅压典型 25mΩ 不能证明所有欠压和温度下的通断。|
|U6/21|[TI BQ27427](https://www.ti.com/lit/ds/symlink/bq27427.pdf) SLUSEB5B pp1、3|C3 BAT 供电，C2 SRX 是采样输入，之间集成约 7mΩ 分流。B3 专用 LDO 要求 2.2µF，原件标 4.7µF，双侧剩余电量互相影响，不能按四颗电芯独立证明。|
|U4|[TI TPS62A01](https://www.ti.com/lit/ds/symlink/tps62a01.pdf) SLUSEG9E pp3、5、9、12 表8-3|PWM 时 FB 591–609mV，100% 占空比仍为降压。1µH 配 22µF 是对应区间推荐例。板上 L1 标 DFE201610E-2R2M=P2，按编码疑为 2.2µH，账本 UNKNOWN，不据此锁定值或判定失稳。没有 OUT 侧对地电容可以直接由网表证明。|
|U5|[TI LP5907](https://www.ti.com/lit/ds/symlink/lp5907.pdf) SNVS798Q pp3、6|DQN 的 OUT1、GND2、EN3、IN4 与符号相符。双侧各 1µF 研究值，需有效值至少 0.7µF，并校核输出 ESR 5–500mΩ。|
|U7/8/22/23|[TI BQ25170](https://www.ti.com/lit/ds/symlink/bq25170.pdf) SLUSDJ8A pp3、4、6、14、20|IN 和 OUT 各 1µF，27k 与 24k 分别 4.20 和 4.35V。300 AΩ 除以 RISET 只是快充设定，30k 条件下 3.8V 输出可到 11mA。不同槽无支路峰值保证。|
|U9/10/24/25|[TI BQ2970](https://www.ti.com/lit/ds/symlink/bq2970.pdf) SLUSBU9I pp3–6|00 和 03 的 OVP/UVP 名义分别为 4.275/2.8 和 4.425/2.3 V。均须核最坏 REG、保护延时、线损、电芯许可电压及单故障。03 在原板 MPN 缺失，U10/U25 继续 HOLD。|
|U11/20|[ADI MAX98357A](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf) 19-6779 Rev16 p15|TQFN 双电源脚为输入，3、11、15 回流。17 外露垫接地散热，芯内无连接，按被动散热脚保留。BTL 输出有源。|
|U3|[Bosch BMI270](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf) DS000-08 p135|I²C 模式 CSB 上拉、SDO 地址低，5、8 电源，6、7 地。辅助口能力和 DNC 配置分别表达。|
|U1|[Espressif ESP32-S3](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) v2.2 pp21–22 及绑带章节|8、41、42、51、52 具有 GPIO 功能，逻辑能力和原理图 NC 分开记录。不分配绑带、内置存储或未接脚。|
|U19|[TI TLV9022](https://www.ti.com/lit/ds/symlink/tlv9022.pdf) SNOSDA3H pp1、4|7 为开漏 OUT2，未接。第一路阈值只按现有分压复核，禁止用新料代换。|
|D1/2|[ST USBLC6-2](https://www.st.com/resource/en/datasheet/usblc6-2.pdf) DS4260 Rev7 pp1–2|SOT23-6 成对钳位，1/6、3/4 各一路，5 接被保护的高端，2 接地。1.1V 是 10mA 表列值，不等于微安下 VF。|
|U27/36、U28/37|[TI TLV7031](https://www.ti.com/lit/ds/symlink/tlv7031.pdf) SLVSE13J pp3、18、34，[TI TPS22919](https://www.ti.com/lit/ds/symlink/tps22919.pdf) SLVSEN5B pp5、13–14|DCK 推挽比较器，仍须确认 MCP6566 命名封装和实料。负载开关 QOD 接 VOUT 时关断下拉，24Ω 典型，失去输入时不保证。|
|U2/U35 与前代隔离研究|[EA05 原件依据](../ce5/sources.md) 及 [EA04 依据](../ce4/sources.md)|继承低电流替代和看门狗的厂商条件限制，不能将隔离受控源视为实际充电器。|

图形复核用本地 Poppler。原文件 SHA256，按上表 onsemi、Diodes、TI CSD、ST 排列。

- fdad6e969c3dd724e15c2792024088073249aab2a4ca1294080f10f8907b2295
- e3e39ce6c407318e87879bcd2920304308257883718863a87f6e295677cc3741
- d4623adcf700327fae30092d2426a162d1ea57f09841e60c2ca2fdf244c5d449
- bc30154f310cd631043214ed52571daefe04270587ec55072d49a23bd18b9068

可得性只核原厂目录与订货表。库存、交期、实购物料真伪、许可转让、单价、整机功耗、占板禁区和热耦合未得到采购或实测证据。研究电容未选介质、尺寸或 MPN，不计入在板数量、功耗、面积和成本。实际封装和坐标逐项见 BOM.csv，非额外可用空间。
