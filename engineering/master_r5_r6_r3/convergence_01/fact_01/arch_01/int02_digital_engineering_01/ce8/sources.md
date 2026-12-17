# J08 证据索引与输入权限

工程证据优先采用 T0.json 的固定 Git 字节。本文中的 P 是 059e660a88b96d23ec223d5aec40f205037a8703，Z 是 9332f577fa08e9f741ef3f98564673d2e68b1104。manuals.json 记录本次按 P 的 literature.json 重核的 14 份原厂文档、页数、地址和文件摘要。网页若变版应核原摘要。第三方 PDF 未再分发。额定、典型、模型、试件和实测分开，未确认的价格、库存、实物误差、寿命和温度均 UNKNOWN。

## 独立封装证据

|对象|定位和几何，单位 mm|结论与复核方法|
|---|---|---|
|[onsemi NST3946DXV6T1G](https://www.onsemi.com/pdf/datasheet/nst3946dxv6t1-d.pdf#page=13)|Rev 4 第 1 页内部连接，13 页 CASE 463A Issue J 顶视和推荐焊盘。NPN E/B/C 为 1/2/6，PNP 为 4/5/3。顶视左下 1，向右 2、3，上排从左 6、5、4。节距 0.50，焊盘 0.30×0.45，两排中心 y=±0.675|旧库 1 在左上，长 0.60、y=±0.65。按板面在局部坐标镜像 y 后施加原旋转。先从器件图重建端号，再核 PCBNew 触铜和网表。新库仅 7 处使用，详见 pins.csv 和 pads42.csv。旧库的 Q_HP 四处不在授权内。|
|[PUI Audio DMM-4026-B-I2S-R](https://api.puiaudio.com/filename/DMM-4026-B-I2S-R.pdf#page=6)|2019 PDF 第 1、3、6、7 页。按底视水平镜像再顺时针 90° 使声口向左。1 选槽、2 配置地、3 电源、4 环地、5 WS、6 SCK、7 SD。4 环外径 1.65、内径 1.05，中心 x=−1.00。六焊盘 0.4×0.6|原孔 x=−0.75、直径 0.90，净余 0.525−0.45−0.25=−0.175。MK1 原铜已连接，旧 2、6 实际重叠。仅用 KiCad 独立导入新环，检查中心留空和环上两点。无孔或铜转移。|
|[ROHM RB521CM-30T2R](https://fscdn.rohm.com/en/products/databook/datasheet/discrete/diode/schottky_barrier/rb521cm-30t2r-e.pdf#page=4)|Rev006 第 1、4 页 VMN2M，K1/A2，0.55×0.45、中心距 0.95 对照原 IPC 0.60×0.45、0.85|13 处逐脚两向对齐。尺寸偏差单列，未证电气反接。4 处 D_BEN 的历史身份约束保留。未改动。|

## 供电与负载

- [TPS62A01DRLR Rev E](https://www.ti.com/lit/ds/symlink/tps62a01.pdf#page=12) 第 3～5、12～13 页，VIN 2.5～5.5 V。表 8-3 的 1 µH / 22 µF 组合按 −50%～+20% 筛查。11 µF 是本组合的试算下界，不推广成该芯片所有工作条件的硬下限。主版 L1 为 2R2M，未批准替换。反馈 453 kΩ / 100 kΩ，上电 3.318 V 仅标称目标。
- [LP5907SNX-1.8/NOPB Rev Q](https://www.ti.com/lit/ds/symlink/lp5907.pdf#page=6) 第 3～6、15 页，2.2～5.5 V，输入输出全条件按脚注要求大于 0.7 µF，输出不高于 10 µF，ESR 5～500 mΩ。表中 0.7 仅为差值原点，相等不能签认。1.71 V 是研究用 −5% 对照。
- [BQ25170DSGR Rev A](https://www.ti.com/lit/ds/symlink/bq25170.pdf#page=3) 第 3～6、14、20 页。VIN 3.0～6.6 V，IN、OUT 各就近至少 1 µF，TS 分槽。按 270～330 AΩ 和 ±1% 电阻，15 kΩ 对应 17.82～22.22 mA，19.1 kΩ 对应 14.00～17.45 mA。不能作为严格小于 10 mA 的电芯端保护。27/24 kΩ 对应 4.2/4.35 V，保护器、温度、反向、时限和复位详见 P 的 ce7/slots.csv 与 ce7/sources.md。 [BQ25180](https://www.ti.com/lit/ds/symlink/bq25180.pdf) 的复位充电 10 mA 也不能用来签认。保留 P 中独立 SYS 和保护方案的反证。
- 22 µF [GRM155R60J226ME11D](https://www.digikey.com/en/products/detail/murata-electronics/GRM155R60J226ME11D/5253988) 和 2.2 µF [GRM033R60J225ME47D](https://www.digikey.com/en/products/detail/murata-electronics/GRM033R60J225ME47D/5877388) 只作 0402、0201 目录线索。6.3 V 额定、±20% 不能替代直流偏压、老化、实际 ESR、批次或封装保证。envelopes.py 中两套含预留尺寸为几何假设。供应、合法可购区域、交期和单套含税费用未获确认。没有发出询价或订单。
- S1～S4 见内包 ce7/sources.md。[ESP32-S3 v2.2](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) 第 65～68、73、75 页。3.3 V，BLE 发/收 176/93 mA，Wi-Fi 54 Mb/s 发/收 291/88 mA 用作离线压力，唤醒与等待以 49.6/13.2 mA 代入。BLE 无法证明 BR/EDR HFP。P 的电源、电芯、音频、IMU、摄像接口、隐私联锁与光机假设继续受原限制。
- budget8.py 和 events.csv 明列双工时间互斥，外设同时工作。BLE 2 Mb/s ×70%、Wi-Fi 54 Mb/s ×60% 为有效速率试值。吞吐按 0.75、1.15 倍，摄像与光机按 2.1、0.5 倍做组合压力，两侧值不是置信区间。手机和云的能耗没有并入眼镜。低功耗状态无重联保证。时延、协议、缓存、HFP、HD、可视性均待实证。电池 40/31/40/31 mAh、温度、SOC、DCIR、SOH 只是 P 的计算输入。
- 电阻、开关、监听阈值、考察边沿、接触阻抗、线圈 DCR、寄生、0.85/0.86 效率、散热系数和材料密度均为条件参数。没有真实 PCB 回路提取或器件厂商闭环模型。以原厂合格曲线、PCM、PACK 和同版测量资料替代之前，禁止对外宣称保证值。
