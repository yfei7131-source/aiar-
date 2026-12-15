# EA03　元件依据与建模边界

同版位号来自原生 .kicad_sch、.net 和 .kicad_pcb，逐脚记录见 FACT.json。表中页码采用厂商打印页。原厂文字与额定数据不构成对本板、封装焊接或实物样品的认证。下述资料只链接，不再分发原厂文档。

## A0 和保护链

| 依据 | 对应事实和适用边界 |
| --- | --- |
| [Espressif ESP32-S3 v2.2](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) pp13、17、22、26、31、64、67–68、77–78 | FH4R2 为 Quad flash 4 MB 和 Quad PSRAM 2 MB。保留 GPIO26–32 和全部绑带。36/37 仅为评估项。3.3 V 系列典型 CPU、休眠、RF 点只作模式代理。片内存储、无线并发、启动、应用负载和占空比未测。FH4R2 焊盘与普通型有区别。 |
| [Bosch BMI270 -08](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.PDF) p26、[PUI DMM-4026-B-I2S-R](https://api.puiaudio.com/filename/DMM-4026-B-I2S-R.pdf) p1、[ADI MAX98357A](https://www.analog.com/en/products/MAX98357A.html) | IMU 正常 685 µA，挂起 3.5 µA 作代理。单麦 0.82～1 mA，停钟取 5 µA。功放静态 2.4 mA，扬声器合计 20 mW 和效率 80% 是情景假设。 |
| [TI TPS62A01](https://www.ti.com/lit/ds/symlink/tps62a01.pdf) SLUSEG9E pp3–5、12 和 §8.2、[LP5907](https://www.ti.com/lit/gpn/LP5907) p3、[SNX 订货编码](https://www.ti.com/product/LP5907/part-details/LP5907SNX-1.8/NOPB) | U4 在 1.8 V 及以上输出的 1 µH 设计矩阵及有效输出电容下界需满足手册条件。非开关 20 µA 不代替实际效率。U5 为 DQN，1 OUT、2 GND、3 EN、4 IN，输入输出各核查 1 µF。BAT、VSYS 和 3V3 电容不能互代。 |
| [KEMET T527](https://search.kemet.com/download/specsheet/T527I107M006ATE100)、[Murata GRM188R60J476ME15](https://ds.murata.com/simsurfing/mlcc.html?partnumbers=%5B%22GRM188R60J476ME15%22%5D)、[TI BQ27427](https://www.ti.com/lit/ds/symlink/bq27427.pdf) p1 | T527 100 µF ±20% 及目录 ESR，四只 47 µF 的直流偏置残留只做扫描，没有曲线签认。两侧电量计正常 50 µA、休眠 9 µA、内阻典型 7 mΩ。仿真 Rmeter 10 mΩ 含假设附加 3 mΩ。 |
| [SG Micro SGM8199](https://www.sg-micro.com/rect/assets/04e26767-5095-4d9e-b551-aba2e3c5e5ea/SGM8199.pdf) 2023-05 pp2–4 | A2 引脚 1 REF、2 GND、3 VCC、4 IN+、5 IN−、6 OUT。模型 100 V/V。68 kHz 为特定 5 V、10 kΩ、10 pF 条件的典型响应。±0.4% 和 250 µV 仅用于边界。10 mA 下两个研究分流值分别给出 3.30 和 2.15 mV，不能套用 5 mV 测试点保证。 |
| [TI TLV9041](https://www.ti.com/lit/ds/symlink/tlv9041.pdf) SBOS836H p3、[REF3312](https://www.ti.com/lit/gpn/REF3312) p4、[Microchip MCP6566](https://ww1.microchip.com/downloads/en/DeviceDoc/MCP6566-6R-6U-7-9-1.8V-Low-Power-Open-Drain-Output-Comparator-DS20002143G.pdf) DS20002143G pp1、4 | 按 DCK、DBZ 和 SC70 核对。双极性运放输入、参考输出和开漏比较器分列。80 ns 仅为 100 mV 过驱及指定共模的高转低示例，低过驱、门负载、实际关断、1.25 V 启动和掉电均未证。 |
| [TI TPS3700](https://www.ti.com/lit/ds/symlink/tps3700.pdf) SBVS187G pp4、6 | DDC 开漏窗口，396～404 / 387～400 mV 门槛输入，输入漏电纳入 keeper.json。47 µF 储能试验的 130 µA 是监视、控制及漏电总额假设，2.3 V ±0.1 V 理想开关与行为锁存不代表实物门限、450 µs 响应或独立电源保证。 |

## 四槽筛选

| 路线与依据 | 复位、全温与接口 | 代价与出口 |
| --- | --- | --- |
| [BQ25170](https://www.ti.com/lit/ds/symlink/bq25170.pdf) SLUSDJ8A pp6、14、16、21 | 现有四独立电阻设置。10～800 mA 范围内 KISET 270/300/330 AΩ，按 1% 扫描。要严格低于 10 mA 需实际电阻大于 33 kΩ，超出 30 kΩ 范围。低于 50 mA 的 ISET 滤波与稳定性待证。 | 约 4 mm²/槽。RB/LB 上界 22.22 mA，RR/LR 17.45 mA。保留为基线。 |
| [BQ25155](https://www.ti.com/lit/ds/symlink/bq25155.pdf) SLUSDO1B 2023-08 pp5–12、19–22、34、41、54–56、59、66 | 7 位 0x6B。CE 内部下拉约 900 kΩ，VIN 有效时悬空可充。上电 4.2 V、10 mA、PMID 4.5 V，50 s 看门狗可回默认。7.5 mA 仅 TJ=25°C、快充大于 5 mA 时按 ±5% 比较。预充精度条件 −40～85°C。终止误差给在 100 mA 点。 | YFP 20 球约 3.2 mm²/槽。47 kΩ 上拉、提前独立隔离和单通道读回均不能补足全温保证。独立回路 TS 10 kΩ 并 10 kΩ，80 µA 偏置只在规定温区使用。充电计时、温控、线性耗散和电芯限制需联合验证。 |
| [BQ25180](https://www.ti.com/lit/ds/symlink/bq25180.pdf) SLUSE99C 2023-01 pp4–7、20、24、31–32 | 7 位 0x6A。无独立 CE，TS/MR 复用。0x04 复位 0x05，CHG_DIS=0，电流默认 10 mA。5 mA 起可设，VIN=5 V 时快充电流 ±10% 只覆盖 ≥40 mA。看门狗超时参数回默认。 | 约 1.76 mm²/槽。电压 ±0.5% 作筛选，不能推导低电流保证。不能以写寄存器保证失效安全。 |
| [ADI LTC4071](https://www.analog.com/en/products/ltc4071.html) 产品数据 | 低功耗并联充电及低电切断，4.0/4.1/4.2 V，不支持 4.35 V。无四槽共地址问题。 | 不满足 RR/LR，独立分流损耗和故障热仍需评估。无已核实库存或含税报价。 |
| [BQ2970x](https://www.ti.com/lit/ds/symlink/bq2970.pdf) SLUSBU9I pp3–6、[CSD85301Q2](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf) SLPS521A pp1、3、9–10 | 00/03 的 OVP 4.275/4.425 V，0～60°C ±20 mV，最长 1.5 s。UVP 2.8/2.3 V，25°C ±50 mV。OCD 是 100/160 mV，不能按 mA 解释。时延、OCC、短路、FET 栅压条件见 ce2/slots.json。 | 00 不适配 4.35 V。03 有正电压间隙仍需 UVP 和 OCD 配合。双管公共漏极依赖 3、6 脚外接，保留 PCM 断开与 VSS 漂移风险。 |
| [TCA9546A](https://www.ti.com/lit/ds/symlink/tca9546a.pdf) pp1、3 | RESET 低或 POR 全断，允许多路同时选通。A0～A2 接低，0x70，外部逐槽独占及读回是额外条件。 | 四种地址掩码不能防止同因误开。DSBGA 走线、去耦面积、普通通孔逃线、贴装、独立电源及器件供应均未证。 |

## 装配与接口

- [TCA6408A](https://www.ti.com/lit/ds/symlink/tca6408a.pdf) pp3–4，RSV P2 为 4 脚，P7 为 10 脚，串行诊断口不能构成硬件安全路径。[Arducam Mega SPI](https://docs.arducam.com/Arduino-SPI-camera/MEGA-SPI/MEGA-SPI-Camera/) 用于四线及电流对照。8 MHz 和 3 MP 56/136 mA 沿用 ce2/ICD.json，实配模组未定。码块、帧长、重传及时限均为 link.py 假设。
- [Diodes BAT54CT](https://www.diodes.com/datasheet/download/BAT54T.pdf) DS30259 Rev.17-2 pp1、4，建议 X=0.40、Y=0.51、C=1.29 mm，外形最大 1.70 × 1.75 mm。Section.pretty 仅作几何研究，编号按原库，试验庭院 1.90 × 2.00 mm 不作为制造规则。板上原 1.64 mm 方形庭院不足。焊盘镜像与极性须同时定案。
- 工程中未有实测电芯 SOA、实际偏压电容量、温度轨迹或完整配偶件图纸。外部资料仅校核可公开读到的器件项目。无新报价、样品或厂商模型签认。
