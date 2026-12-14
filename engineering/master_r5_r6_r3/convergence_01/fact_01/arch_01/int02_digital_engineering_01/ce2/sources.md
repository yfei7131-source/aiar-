# 原厂证据索引

2026-12-14 以公开可读页复核。未打包外部 PDF，不以网页状态断言现货或可采购。旧版文件精确摘要和来源见固定父 FACT_COST.json 的 sources 区及 ce2/T0.json。下列页码为数据表正文，动态页按产品条目。网页再次读取的二进制摘要未知。

| 适用项 | 来源 | 使用条件 |
|---|---|---|
| C1 低过驱与 U39 | [TI TLV9022 SNOSDA3H](https://www.ti.com/lit/ds/symlink/tlv9022.pdf) §7.1.1.3 及封装表 | 小过驱时传播变慢，DSG 是 8 脚。未得到该输入斜率下保证时间。 |
| C1 开关与降压 | [TPS22946 SLVS984B](https://www.ti.com/lit/ds/symlink/tps22946.pdf) pp1,19 和 [TPS62A01 SLUSEG9E](https://www.ti.com/lit/ds/symlink/tps62a01.pdf) pp3,9 | 最低限流档与 U4 的 DRL 引脚、满占空压降。 |
| C1、C3 主控 | [ESP32-S3 系列](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) 固定 v2.2 pp13,16–17,21–22,26,31–33,77–78 及在线系列表 5.9 附近 | FH4R2 的 Quad PSRAM，绑带复用、管脚、参考焊盘。40/80 MHz WAITI 及 BLE 仅系列典型代理，在线版本命名有差别，含存储器电流可能更高。未变更 SKU。 |
| C2 | [TI BQ25170 SLUSDJ8A](https://www.ti.com/lit/ds/symlink/bq25170.pdf) pp3,6,14,16,21,32–34 | 充电电流系数适用开区间、热调节条件、VSET、TS 和低流 RC 建议，未指明本试验 RC 数值。 |
| C2 | [TI BQ2970 SLUSBU9I](https://www.ti.com/lit/ds/symlink/bq2970.pdf) pp3–6 和 [CSD85301Q2 SLPS521A](https://www.ti.com/lit/ds/symlink/csd85301q2.pdf) pp1,3,9–10 | 00、03 和对照 04 的配置、定时和两只分立 MOS。直流规格的测试电压与可编程故障阈值条件分列。 |
| C2 比较 | [BQ25100 SLUSBV8C](https://www.ti.com/lit/ds/symlink/bq25100.pdf) pp3,5、[BQ25180 Rev C](https://www.ti.com/lit/ds/symlink/bq25180.pdf) p1、[BQ25155 SLUSDO1B](https://www.ti.com/lit/ds/symlink/bq25155.pdf) pp10,55 | 充电范围、25°C 调节误差与默认值。未证明全温及单故障。 |
| C3 计数与 USB | [TCA6408A SCPS192E](https://www.ti.com/lit/ds/symlink/tca6408a.pdf) pp3–4、[TUSB320LAI SLLSEQ8D](https://www.ti.com/lit/ds/symlink/tusb320lai.pdf) p3 | RSV 端口与控制方向，尾板 PORT 和 EN_N 及 VDD。端口定义不证明有效启动。 |
| C3 模组对照 | [Arducam Mega SPI 系列对照](https://docs.arducam.com/Arduino-SPI-camera/MEGA-SPI/MEGA-SPI-Camera/) 动态规格表 | 四线、8 MHz、目录电流，未证明帧上界或尺寸适配。 |
| C4 角色冲突 | [TPS3840 SNVSB03E](https://www.ti.com/lit/ds/symlink/tps3840.pdf) pp22–24,30、[TLV9041 SBOS836H](https://www.ti.com/lit/ds/symlink/tlv9041.pdf) p3 | 复位输出和阈值、SC70 引脚核对。 |
| C5 比较 | [Nexperia PMBT3906VS 2022-12-28](https://assets.nexperia.com/documents/data-sheet/PMBT3906VS.pdf) pp1–2、[onsemi NST3946DXV6](https://www.onsemi.com/pdf/datasheet/nst3946dxv6t1-d.pdf) p1、[Panasonic ERJ2BQFR33X](https://industrial.panasonic.com/ww/products/pt/current-sensing-chip-resistors/models/ERJ2BQFR33X) 产品规格 | 双 PNP 和互补对管功能差别及 0.33 Ω 目录规格。供应、引脚复用及价格均未签认。 |

固定工程索引中的 04 和 05 来源只读。04 的电压源和电芯目录条目、05 的草案工况只用于反证与试验设计。主候选和只读比较严格分开。
