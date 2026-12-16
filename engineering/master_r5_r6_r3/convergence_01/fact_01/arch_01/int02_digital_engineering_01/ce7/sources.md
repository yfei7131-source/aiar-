# CR07 设计依据与取值限制

按 2026-12-16 任务版本。资料仅供核验，第三方手册不随包发布。[资料摘要索引](literature.json) 对应下载原始字节，个别网页仅固定链接和表项。器件使用原厂的推荐工作条件，绝对最大值和典型消耗不能用作安全设计保证。S1～S4 是预算输入。详细输入文件见 [trace.csv](trace.csv)、[slots.csv](slots.csv) 和 [T0.json](T0.json)。

## 负载和接口

- S1 [Espressif ESP32-S3 v2.2](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf)，第 13、17、22、28～29、32～34、65～68、73、75 页。表 6-9 与 6-13 供 BLE 2 Mb/s 理想物理层试算，分组有效吞吐及对应平均电流未知。U1 ESP32-S3FH4R2 为 4 MB Quad Flash 和 2 MB Quad PSRAM。3.3 V、25°C 下表列 Wi-Fi 54 Mb/s 19 dBm 发射峰 291 mA，接收峰 88 mA，BLE 0 dBm 发射峰 176 mA，接收峰 93 mA。CPU 表的首列电流按 40 MHz WAITI 13.2、单核 16.2、80 MHz 单核 28.4、双核 33.1、160 MHz 双核 49.6 mA 作为离线计算代理。轻睡 240 µA 加本规格 PSRAM 例值 40 µA，深睡仅 RTC 内存取 7 µA。GPIO0 上拉，GPIO46 下拉，启动保持 3 ms。VDD_SPI 可为输入或输出，未擅改为电源驱动。U0TXD、U0RXD 经复用为 GPIO43、44，GPIO33 注意 SPI 电压域。40 MHz [Y1 分销目录](https://item.szlcsc.com/684431.html) 与 [CL 二级索引](https://wiki.adom.inc/p/pg_em4gmadpqf) 仅供 7.5 pF 敏感性试算。没有合格原厂批次、ESR 与拉偏曲线。
- S2 [Bosch BMI270 BST-BMI270-DS000-08 v1.6](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.PDF)，2026-03，第 26、109 页。继承 ce3/sources.md 正常 685、挂起 3.5 µA。0x53 上电 0，bit3 输出未使能。开漏、极性、脉冲及中断映射须显式配置。本地下载截断，仅采信在线表和固定前代证据。
- S3 [PUI Audio DMM-4026-B-I2S-R](https://api.puiaudio.com/filename/DMM-4026-B-I2S-R.pdf)，2019 版，第 1、3、6、7 页。供电 1.62～3.63 V，单麦工作典型 820 µA、上限 1000 µA，停钟按 5 µA。双麦每帧 64 位，48 kHz 对应 3.072 MHz，数据有效延迟上限 18 ns。半周期 162.76 ns，45% 相位仅 146.48 ns，扣除 18 ns 留 128.48 ns 给接收建立、飞行及偏斜，实际裕量未知。原图 1 脚选右高左低，2 脚 CONFIG 接地，3 电源、4 地、5 字选、6 时钟、7 三态数据。0.1 µF 局部旁路与总线 100 kΩ 下拉只在隔离图。两板现有焊盘 2 与 6 直接重叠，原声学试件不能验收该封装。
- S4 [ADI MAX98357A Rev16](https://www.analog.com/media/en/technical-documentation/data-sheets/max98357a-max98357b.pdf)，2026-02，第 1、4、15 页。2.5～5.5 V，按既有 ce3 假设单路 2.4 mA 和双路合计 20 mW 音频、80% 效率，随供电和频率变化。散热焊盘接实地，内部不接，不能充当电源。SD_MODE 低态比较沿用 R1-D 的 0.16 V 和 50 µs 筛查。未模拟真实音量、滤波及听感。
- [TCA6408A SCPS192E](https://www.ti.com/lit/ds/symlink/tca6408a.pdf) 第 4 页，U2.8 P5 上电为输入，改为推挽输出可能与 [TLV7031 SLVSE13J](https://www.ti.com/lit/ds/symlink/tlv7031.pdf) 第 3 页 U27 输出冲突。U27、U36 板端 MPN 未锁定。保留 ce6 的左湿态自锁、钳位和复位失败。禁止由固件强拉高解除。候选要求只读采样加独立串联硬件否决，默认关闭。
- [TUSB320LAI SLLSEQ8D](https://www.ti.com/lit/ds/symlink/tusb320lai.pdf) 第 3、4、22、28 页，U35 低 PORT 为 UFP，低 EN_N，ADDR 空为 GPIO 模式，VDD 需在 25 ms 内爬升，断电非容错端可能反供。R_TUSB_VBUS 909 kΩ ±1% 对表列 900 kΩ 需核上界。[TPS22919 SLVSEN5B](https://www.ti.com/lit/ds/symlink/tps22919.pdf) 第 3 页，U28/37 的 5 脚为内部下拉路径，不能建模为正常供电输出。USB 外接源条件未知。

## 开关、旁路及监控

|器件与版本|核对结果|本轮处理|
|---|---|---|
|[onsemi NST3946DXV6T1/D Rev4](https://www.onsemi.com/pdf/datasheet/nst3946dxv6t1-d.pdf) 2025-11 p1|Q1 为 PNP，E/B/C 为 4/5/3。Q2 为 NPN，E/B/C 为 1/2/6。与工程父 engineering/master_r5_r6_r3/DELIVERY_REPORT_IC01.md 第 33 行相反|按图逐脚还原原有功能，7 个同型号位号。未旋转贴装，未释放焊盘。仍需实物标识、引线框架和厂家封装图交叉签认|
|[ROHM RB521CM-30T2R Rev006](https://fscdn.rohm.com/en/products/databook/datasheet/discrete/diode/schottky_barrier/rb521cm-30t2r-e.pdf) 2019-07-16 p1|1 阴极、2 阳极。30 V、100 mA 额定不证明动态钳位有效|13 处恢复器件极性与图形，4 处 D_BEN 保留 EXCLUDED 争议|
|[TI TPS62A01DRLR SLUSEG9E](https://www.ti.com/lit/ds/symlink/tps62a01.pdf) pp3、5、12～13|2.5～5.5 V 降压，EN 接 VSYS，PG 开漏未用。表 8-3 的 1 µH、22 µF 组合预期有效容量 −50%～+20%，10 µF 档不支持附加前馈电容|原 L1 的 2R2M 不是已签认 1 µH。453 kΩ/100 kΩ 设定 3.318 V，100 kΩ 恰在建议上界。低电量直通有压降。隔离 22 µF，0805 试截面不能准入|
|[TI LP5907SNX-1.8/NOPB SNVS798Q](https://www.ti.com/lit/ds/symlink/lp5907.pdf) pp3～6、15|DQN，2.2～5.5 V 输入，IN 与 EN 接 3V3。有效输入及输出至少 0.7 µF，输出至 10 µF，ESR 5～500 mΩ|2.2 µF 假设仅余 50% 尚有 1.1 µF。未证启动、反向和偏压实值。相机峰端耗散还须加 LDO 电压差|
|[TI BQ27427 SLUSEB5B](https://www.ti.com/lit/ds/symlink/bq27427.pdf) pp3、13～14|C3 为 BAT，C2 采样，B3 是内部调节输出，要求至少 2.2 µF|4.7 µF 标称本身不能判错，偏压后有效值未知。两侧分流路径不能代替逐槽绝对峰证明|
|[TI BQ25170DSGR SLUSDJ8A](https://www.ti.com/lit/ds/symlink/bq25170.pdf) pp3～6、14、20|WSON 2×2 mm，VIN 3.0～6.6 V，OUT 至 4.4 V。上电电阻检测，无默认软件禁充。IN/OUT 各至少 1 µF 近地。TS 独立接各槽，STAT/PG 未接，热调节与安全断能分开|按 270～330 AΩ 及电阻 ±1% 计算表 slots。满充设定 ±0.5% 为 25°C 条件。30 kΩ/3.8 V 仍为 9～11 mA，2.5 V 预充 1.4～2.6 mA。不能外推实际两档预充最坏值|
|[TI BQ2970 SLUSBU9I](https://www.ti.com/lit/ds/symlink/bq2970.pdf) pp3～6 和 [CSD85301Q2 SLPS521A](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf) p1|保护器 BAT 工作 1.5～8 V。00 和 03 的 OVP 标称 4.275/4.425 V，25°C 偏差 10 mV。低端两只独立 MOS 共漏，PCM 操作需验证故障解除及负端漂浮|25°C OVP 最低与 REG 最高之间为 44/43.25 mV，不能视为电芯安全裕量。03 身份未证。−100 mV 检测和毫秒延时不能实现逐支路 10 mA 硬限制|
|[TI BQ25180YBGR SLUSE99C](https://www.ti.com/lit/ds/symlink/bq25180.pdf) pp4～8、31～32、39|8 球封装。推荐 VIN 2.7～5.5 V，BAT 2.2～4.6 V。0x03=0x46 为 4.20 V，0x04=0x05 允许充电，设定 10 mA。40 mA 以下缺表内同等精度保证|5 mA 编程无全角安全保证。BAT 及 IN 各 1 µF 起，SYS 至少 10 µF 并考虑偏压。TS/MR 复用，须独立断能、上电互锁、热失效保护及分路总线。不得并联四个 SYS|
|[TI TPS63900DSKR SLVSET3D](https://www.ti.com/lit/ds/symlink/tps63900.pdf) pp1、3～4、12～18|2.5×2.5 mm，VIN 1.8～5.5 V。SEL 低，CFG3 16.2 kΩ，CFG1/2 为 36.5 kΩ/0 Ω，两档 3.3 V。2.2 µH，两侧 22 µF 研究值|转换器只接独立储能之后，未启用其输入限流档。每槽仍须独立硬件限流，禁止直接接电池。软启动、使能延迟、纹波、电感饱和、CFG 寄生、失效和脉冲驱动未证|

## 可得性和费用

[LP400718 目录](https://li-polymer-battery.com/3-7v-rechargeable-li-polymer-battery-lp400718-40mah-without-protection-circuit/) 给出 40 mAh、3.7 V、最大充电 20 mA、连续放电 40 mA、未带 NTC，但同页标题与表内 PCM 描述互相冲突。即使接受 20 mA，基座 ISET 的上界仍超出 2.22 mA。[Grepow GRP220535 目录](https://www.grepow.com/shaped-battery/ultra-narrow-battery.html) 标示 31 mAh、4.35 V、2C、2.38×5.6×35 mm。以上不能证明实际封装、保护、脉冲 SOA 或全温寿命。4.35/4.20 V 不用作全程平均放电电压。

[DigiKey BQ25180YBGR](https://www.digikey.com/en/products/detail/texas-instruments/BQ25180YBGR/15857374) 检索快照显示 3061 颗、单片 USD 3.01，四片按该单价为 USD 12.04，仅用于隔离比较。[BQ25170DSGR](https://www.digikey.com/en/products/detail/texas-instruments/BQ25170DSGR/14124032) 缓存有零库存记录，[U4](https://www.digikey.com/en/products/detail/texas-instruments/TPS62A01DRLR/16516654) 和 [U5](https://www.digikey.com/en/products/detail/texas-instruments/LP5907SNX-1-8-NOPB/5178246) 可查剪带目录。索引可能延迟，不能推断现货、国内交期、批次、税运和人民币实付。未获完整报价，禁止以零替代，未询价或下单。
