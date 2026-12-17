# J09 ｜ 输入、器件证据与适用边界

固定源根 [P](https://github.com/yfei7131-source/aiar-/tree/f2b6f3c7e3961ce5b16cd7ab2c5c4108f04523f7/engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01)。前代资料版本和摘要见 ../ce7/literature.json、../ce7/sources.md 与 ../ce8/sources.md。新增在线资料按本轮 2026-12-17 访问表名定位，动态网页修订日期和固定页码 UNKNOWN，不能推及其他版本。只传播必要器件事实和自建模型，不附第三方手册、工具、固件或受限库。仿真参数均为条件量，全轮无新增实测。

## 通信和电源

- S1～S4 沿用 P ce7 的 ESP32-S3 v2.2、BMI270 v1.6、PUI 2019 和 MAX98357A Rev16。ESP32-S3FH4R2 的供电、射频峰值和静态代理见 [原厂规格第 13、17、28～34、65～68 页](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf)。U1.28 PSRAM 专用，U1.29 VDD_SPI 不能为消 ERC 指为输出。传输按 [ESP-IDF Performance 表](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/wifi-driver/wifi-performance-and-power-save.html) 的实验室量级上限参考，Wi-Fi 有效载荷取 30、24、12 Mb/s 场景，无协议达标保证。原始数据描述保留前代射频例子，实际新窗口及发送量以 services 和 rails 列为准。
- S5 [Nordic QIAA 管脚表](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/pin.html)、[Radio 电气表](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/radio.html)、[I²S](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/i2s.html)、[参考电路配置 5 表 13](https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/ref_circuitry.html)。3 V DCDC，发射 0 dBm 4.8 mA、接收 LE2 5.2 mA 典型。时钟、启动和 IF 包络按 5.2 mA 筛查。CPU 3.5 mA、等待 15 µA、睡眠 3.16 µA 和外部时钟 2 mW 都是假设。配置 5 的 10 µH、15 nH、32 MHz、32.768 kHz 及 v1.1 射频元件用于试算，DC1～4、晶体负载、无线匹配和地平面均须按目标版图复核。研究图省略 nRF 的 NFC 和 USB，USB-C 数据经独立掉电隔离到 S3。未确认 DCDC 使能前的启动波形。E24 与 B5 相连，N24 仅按 Fxx 及以后，采购编码不保证芯片修订。EP 是裸焊盘逻辑名。该 SoC 和 S3 均无传统蓝牙 HFP 完整证据，不给 G10 等价认定。
- S6 [nRF52840-QIAA-R 分销页](https://www.digikey.com/en/products/detail/nordic-semiconductor-asa/NRF52840-QIAA-R/7725416) 访问时 7×7 mm aQFN、页面库存 45146、单件 USD 7.71，动态目录参考。未获含税送达价、批次、授权供货或实物。7～8 人民币兑换系数仅作敏感性计算。隔离元件无正式 BOM 资格。常规无源封装不得小于 01005，0402、0603 等仅供候选，不据此缩小安装面积。
- [TI BQ2970 SLUSBU9I 第 3～6 页](https://www.ti.com/lit/ds/symlink/bq2970.pdf)、[CSD85301Q2 SLPS521A 第 1 页](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf)、[BQ27427 SLUSEB5B 第 3、12～14 页](https://www.ti.com/lit/ds/symlink/bq27427.pdf)。按栅极、独立源极、共漏回路及 BQ27427 高侧采样定义核对。SRX 是采样端，不证明驱动。保护动作前、复位中、侧电池移除后均不得把 GND 和 BAT_N 当成一条无条件回路。
- [BQ25170 Rev A 第 3～6、14、20 页](https://www.ti.com/lit/ds/symlink/bq25170.pdf)，ISET 15 kΩ 情形约 17.82～22.22 mA，不能推出逐槽安全。槽别见 ../ce7/slots.csv。X30～33 是隔离限流充电功能要求，并无已选替代料。IN、OUT 旁路分别保留，2.2 µF 候选未证在偏压、温度和老化后满足要求。[TPS22919 SLVSEN5B 第 3 页](https://www.ti.com/lit/ds/symlink/tps22919.pdf) QOD 是关断放电路径。U28/37 及 TUSB320 默认和失供反灌证据沿用 P。输入、状态和使能不能充当供电输出。

## 机械和信号

[PUI DMM-4026-B-I2S-R，2019 第 1、3、6、7 页](https://api.puiaudio.com/filename/DMM-4026-B-I2S-R.pdf#page=6)。底视镜像再旋转到板面，位置不迁移，1 为左右选，2 配置，3 供电，4 地环，5 WS，6 BCLK，7 数据。4×3×1 mm 各 ±0.1，声口直径 0.25±0.05。未注明尺寸的 ±0.15 分别施于两轴作为保守场景。不能当作已知位置度。1.62～3.63 V，工作典型 820 µA，极值 1000 µA。外部时钟 48 kHz×64，45% 半相位减 18 ns 后约 128.48 ns 给接收、平移、飞行及偏斜。U90 需从机与 24 位样本、32 位槽对齐实证，不能用 24 位样本直接认定 64 位帧。两个麦克风的三态时序、数据下拉和麦克风禁能时 Ioff 待证。导声通路的接触密封、频响、防尘、湿态与维修空间未知。

模型文件在 iso 下。令牌、运行时长限额、现场基准与 CE 合规状态 UNKNOWN。外部网页没有命令权。
