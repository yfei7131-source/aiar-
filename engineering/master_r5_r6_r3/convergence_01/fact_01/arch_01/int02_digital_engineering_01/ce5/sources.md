# EA05 原厂和边界索引

2026-12-16，OD367-EA05-r1。引脚均按指定订货号的封装核对。原厂链接用于事实核查，只保存自绘符号、设计和推导。页面存在或订货编码可查不能证明批量库存、温度批次或价格。批次、交货、渠道报价、独立宏模型许可均 UNKNOWN。没有复制厂商 PDF、模型或第三方封装库。工具许可和原环境见 T0.json、log/T0_licenses.json 及 native_logs.tar.xz。真实报价 0。

|原厂依据|工程用法与限制|
|---|---|
|[Diodes DMG2301L](https://www.diodes.com/datasheet/download/DMG2301L.pdf) DS37540 Rev 4-2 pp1–2，2021-06|SOT23 俯视 G/S/D。Q3、Q4、Q7、Q8 原值、焊盘和台账一致才补后缀 -7。体二极管可由 D 向 S 导通。单管无双向关断保证，门极标为输入不代表门极得到正确偏置。|
|[TI BQ25170](https://www.ti.com/lit/ds/symlink/bq25170.pdf) SLUSDJ8A pp1、3、17，2021-04|U7/U8/U22/U23 5、6 为开漏 STAT、PG，未接状态引脚不提供硬件切断。最小设定10 mA与严格上限冲突。|
|[TI TPS62A01](https://www.ti.com/lit/ds/symlink/tps62a01.pdf) SLUSEG9E pp3、9，2024-06 和 [TCA6408A](https://www.ti.com/lit/ds/symlink/tca6408a.pdf) SCPS192E p4，2023-01|U4 DRL.6 PG 开漏，无上拉和可采样路径。U2 RSV.10 P7 双向且上电输入，I²C事务时延阻止其担当快速保护。|
|[TI TUSB320LAI](https://www.ti.com/lit/ds/symlink/tusb320lai.pdf) SLLSEQ8D pp3–4、12，2017-05|U35 PORT 拉低，ADDR 悬空选 GPIO。6–9按该模式标开漏，未实际输出给任何控制端。VSYS 失电时需核非容错端和 VBUS_DET 反灌。|
|[TI BQ27427](https://www.ti.com/lit/ds/symlink/bq27427.pdf) SLUSEB5B pp1、3、6、12，2025-09|BAT 到 SRX 内置高侧检测路径，7 mΩ 为条件典型值。B3 是内部稳压器输出，不能向其他负载供电。要求核 2.2 µF 去耦，C_FG_VDD_R/L 现值4.7 µF 仍隔离。|
|[TI TPS3431](https://www.ti.com/lit/ds/symlink/tps3431.pdf) SNVSB66A pp5–6、10、13，2021-10|CWD 经10k上拉、SET1 高对应170–230 ms。381 µs 是辨识过程典型时长。采用满幅上拉电流仅施加压力，启动时相和电流波形无保证。READY 和 WDO 低时单列消耗。|
|[TI BQ25155](https://www.ti.com/lit/ds/symlink/bq25155.pdf) SLUSDO1B pp5、55，2023-08|默认快充10 mA没有严格裕量。gear/trap 是相同受控源的数值辨析，未模拟完整芯片。BQ25180 与历史主动保护的反例按父版 ce4/V.json 保留。|
|[ADI LTC4126](https://www.analog.com/media/en/technical-documentation/data-sheets/ltc4126.pdf) Rev A pp2–4、8、18–19 和 [TI BQ2970](https://www.ti.com/lit/ds/symlink/bq2970.pdf) SLUSBU9I pp3–6|VSEL 对应4.20/4.35，VREG 上限4.242/4.394。温感禁用阈150–250 mV，不能靠短地禁充。7.5 mA 路线用8.5 mA 压力值，表头条件与 DC 工况差异见父版。四个2×2 mm裸封装共16 mm²，未含隔离和散热。10.2 mW/槽仅5→3.8V的通路功耗。03的UVP典型2.3V与00的2.8V不可互换。|
|[Espressif ESP32-S3](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) v2.2 p4、封装内存表及绑带章节|FH4R2，内部闪存和PSRAM的7个GPIO及启动绑带保留，实际通路对照 ce2/GPIO.csv 和 ce3/serial.csv。未改变相机、启动配置或隐私权限。|

[EA04 固定依据](../ce4/sources.md) 继续约束 TPS7A02、TPS3840、热敏网络、开关、面积、功耗和可购性。[EA03 固定依据](../ce3/sources.md) 继续约束四槽与接口。图中的开断、许可、泄放、匹配、导向二极管与寄生均为数字研究功能，等效电阻及带宽没有采购等级保证。S3 的100 Ω为仿真假设。470 Ω 试件是外加独立元件，不能用接触电阻替代。原生板封装、层和铜未导入任何新拓扑。
