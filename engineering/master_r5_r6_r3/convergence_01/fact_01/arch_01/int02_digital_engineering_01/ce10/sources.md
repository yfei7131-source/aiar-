# HALO-INT02-JOINT-10 Sources & Vendor Evidence Index

All external datasheet facts used in `ce10/` are traceable to vendor documentation. Zero binding supplier quotes (`RFQ WAIT_SEND 0/5`), zero physical bench measurements (`measured=NO`).

## 1. Fixed Repository & Governance Inputs
- `STATE.md` @ `83bff7bb17523ef295e87185f3effdb6f42cf27f` (`Blob f6307722a0101734e4e00c247c694b99c40f5b11`)
- `HALO-INT02-JOINT-10/EXECUTION.md` (`Blob 8dee3814afb5ce56fc3ac3cfcd3aa6346d6f997b`)
- `HALO-INT02-JOINT-10/REVIEW.md` (`Blob 97ba9fee7145cb4ef508ee2c6bb3ec8a2eea2515`)
- `HALO-INT02-JOINT-10/PROMPT_QA_V3.md` (`Blob 912ab911857a73082a68892b058568e34709e30d`)
- `CORE_ENGINEERING_FIRST_V1.0.md` (`Blob cffcd70677f5316088534f452477815a2933a7c8`)
- `AGENT_OUTPUT_SYNC_V1.0.md` (`Blob fbb1f6df2121d3040141d09ff82019c6f2f94d92`)
- `PROMPT_ENGINEERING_STANDARD_V3.0.md` (`Blob 114ac210b372a00e3e0e00364ce01b3768821680`)
- `PROMPT_QA_V1.0.md` (`Blob dd034304425696daa5f3883c36d4a04ef03fffae`)
- Engineering parent `P = 346f5820bedd0898a1c6f5fecb73bf934fb37f1c` (`Tree a47e6a0c1217ac6ab45b3473394d786abba1f01a`)

## 2. T01 Offload & Radio Companion References
- **Nordic nRF7002 Product Specification**: 2.4 GHz TX 191 mA (MCS7, 20 dBm), RX 49.6 mA, TWT 1-min avg 29.5 uA @ 3.6 V nominal (`https://docs.nordicsemi.com/`).
- **Nordic nRF52840 Product Specification v1.7**: Inherited from `ce9/sources.md`.
- **Espressif ESP32-S3 Datasheet v1.6**: Inherited from `ce7/ce8/ce9`.
- **OmniVision OV2640 Datasheet**: 2 MP hardware JPEG sensor, ~140–250 mW typical active power; used as mature offload model benchmark (typical, unmeasured).
- **Realtek RTL8735B / Rockchip RV1106 / Ingenic T40**: 300–600+ mW class H.264/ISP SoCs; cited to confirm continuous HD video exceeds 78.56 mW / 171 mW envelope.

## 3. T03 Componentized Silicon References (24/44 Device-Closed Blocks)
- **TI TPS3839** (`SBVS193D`, p.3, SOT-23-3 DBZ): 150 nA nanopower POR (`X80..X83`, `X62`).
- **TI TLV7031** (`SLVSE13G`, p.4, SC70-5 DCK): 335 nA push-pull nanopower comparator (`X40..X43`, `X60`).
- **TI SN74AUP1G08 / SN74AUP1G04** (`SCES502R` / `SCES501`, p.3, SC70-5 DCK): Low-power single AND / inverter (`X40..43`, `X60`, `X61`, `X62`, `X64`, `X66`, `X70`, `X71`).
- **TI TPS22917** (`SLVSF67B`, p.3, SOT-23-6 DBV): Always-ON True Reverse Current Blocking (`I_RCB <= 1 uA`, `t_RCB ~10 us`), Smart Pull-Down, QOD (`X50..X53`, `X61`).
- **TI TPS22919** (`SLVSEN5B`, p.3, SC70-6 DCK): Self-protected 1.5 A load switch with QOD (`X70`).
- **TI TPS7A02** (`SBVS387E`, p.4, SOT-23-5 DBV): 25 nA Iq 1.8 V AON LDO (`X62`).
- **TI TPS62840** (`SLVSEN4B`, p.4 & Table 2, VSON-HR-8 DLC): 60 nA Iq 750 mA buck (`X63` 3.0 V via 16.2 kΩ, `X64` 3.3 V via 24.3 kΩ).
- **TI TUSB320LAI** (`SLLSEQ8D`, p.3, X2QFN-12 RWB): USB-C CC port controller (`X60`).
- **TI TS3USB221A** (`SCDS277E`, p.4, UQFN-10 RSE): High-speed USB 2.0 switch with guaranteed `Ioff` (`X65`).
- **TI LP5907** (`SNVS798Q`, p.4, X2SON-4 DQN): 1.8 V 250 mA LDO (`X66`).
- **TI SN74AXC4T774** (`SCES898B`, Table 4-1 p.4, UQFN-16 RSV): 4-bit dual-supply `Ioff` bus transceiver (`X67`, `X69`).
- **TI SN74AXC8T245** (`SCES899B`, p.4, VQFN-24 RHL): 8-bit dual-supply `Ioff` bus transceiver (`X71`).
- **TI TCA9517** (`SCPS157E`, p.3, VSSOP-8 DGK): Level-shifting `Ioff` I2C bus repeater (`X71`).
- **SiTime SiT8021** (`Rev 1.04`, p.3, 1508 CSP-4): 1.8 V ultra-low-power 90 uA 3.072 MHz MEMS oscillator (`X68`).
- **TI SN74AXC1T45** (`SCES882`, p.4, SC70-6 DCK): 1-bit 1.8V->3.0V `Ioff` level translator (`X68`).
- **TI SN74LV4040A** (`SCES226`, p.3, VQFN-16 RGY): 12-bit binary ripple counter (`Pin 10 = CLK`, `Pin 5 = QF = /64 -> 48.0 kHz WS`) (`X68`).

## 4. T05 Dual-Mic References
- **PUI Audio DMM-4026-B-I2S-R** (2019 DS p.6–7): Baseline bottom-port I2S `4.0×3.0×1.0±0.1 mm` (FAIL).
- **TDK InvenSense ICS-43434** (`DS-000069 Rev 1.2`, Table 8 & p.17): Bottom-port I2S `3.50×2.65×0.98 mm`, min PCB hole `0.5 mm`.
- **Knowles SPW0690LM4H-1**: Bottom-port PDM `3.10×2.50×0.85±0.10 mm` (`H_max = 0.95 mm`).
- **Knowles SPH0644HM4H-1**: Top-port PDM `3.50×2.65×0.85±0.10 mm` (`H_max = 0.95 mm`, `Ø0.50 mm` top port, 6-pad LGA: `1=VDD, 2=CLK, 3=DATA, 4=GND, 5=SELECT, 6=GND`).
