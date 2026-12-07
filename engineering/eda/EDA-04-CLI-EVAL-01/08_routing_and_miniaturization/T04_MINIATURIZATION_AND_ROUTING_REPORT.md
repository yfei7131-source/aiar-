# T04 合成 AR 镜腿小型化与局部高密布线验证报告

> **范围红线**：本测试严格在合成隔离夹具（`30.0 × 7.5 mm` 4 层板）上运行，**零接触 HALO 正式三板、零采用未批准 H00-B/Option C 电源电路、最小无源器件为 `01005`（严禁 `008004`）、仅使用常规通孔（严禁 POFV/HDI）**。

## 1. 夹具规格与实库器件验证

| 项目 | 实测结果 |
| --- | --- |
| 板框与层数 | `30.0 × 7.5 mm` 窄长 AR 镜腿外形，4 层板（L1/In1/In2/L4） |
| 实库器件（共 10 颗） | `01005` (`RC0100FR-0710KL`, `C364373`) ×4、`0201` (`RC0201FR-0710KL`) ×2、`0402` (`0402WGF1002TCE`/`CL05B104KO5NNNC`) ×2、SOT-23-5 LDO (`ME6211C33M5G-N`) ×1、`0.5 mm` 间距 FPC 连接器 (`AFC01-S08FCA-00`) ×1 |
| 分区布局 | 左区供电（`2.8..11.5 mm`） / 中区 `01005` 端接与高速差分（`15.0..19.8 mm`） / 右区 `0.5 mm` FPC 接口（`25.5 mm`） |
| 差分对与网络类原生约束 | `PCB_Drc.createDifferentialPair('USB_DIFF_90', 'USB_DP', 'USB_DN') -> true`；`PCB_Drc.createNetClass('DIFF_90_OHM', ...) -> true`；读回持久化确认 |
| 过孔约束 | 仅创建 5 颗常规通孔（`0.305 mm` 钻孔 / `0.61 mm` 焊盘，零 POFV / 零 HDI） |

## 2. 局部手动耦合布线 + 原生 `startAutoRouting` 实跑结果

- **手动局部差分逃逸 + 扇出后**：`11` 条铜线、`5` 颗通孔，`drcBeforeAuto.totalCount = 44`。
- **调用 `PCB_Document.startAutoRouting()`**：成功启动作业 `{ "jobId": "autoroute-1" }`，实际新增 `47` 条铜走线（总计 `58` 条），DRC 违例由 `44` 降至 **`27`**。
- **诚实记录工程瓶颈（不夸大）**：
  1. **未实现一次收口**：在 `0.5 mm` 间距 FPC 与 `01005` 密集区及默认 `1 oz` 规则下，自动布线器仍遗留 **`5` 根未连飞线**（`USB_DP_MCU`, `USB_DN_MCU`, `I2C_SDA`, `I2C_SCL`, `VSYS`）及 **`27` 项 `Safe Spacing` 违例**。
  2. **大文件 IPC 返回上限实证**：首次尝试通过 `invoke` 返回 base64 编码的 `8,181,922 B` 3D STEP 触发 `RESULT_TOO_LARGE (result exceeds 8388608 bytes)`；改用 `eda.sys_FileSystem.saveFileToFileSystem` 直接落盘后成功保存并哈希校验。
  3. **FreeCAD 1.1.3 独立 3D 机械干涉及早暴露问题**：对 `8,181,922 B` STEP（`46` solids, `3,817` faces）实测发现：基板尺寸 `29.9747 × 7.4746 × 1.6000 mm`（默认 1.6 mm 正常，反证 T03 的 `0.09 mm` 塌陷确为 KiCad 导入转换器缺陷），但**整板 3D 包络 Y 宽达 `8.5000 mm`（超出 `7.5 mm` 镜腿板宽 `+1.0 mm`）**——因为 `0.5 mm` FPC 实体两侧各悬出板边 `0.5 mm`！这再次证明不能依赖单一 EDA 规则，必须保留 FreeCAD 3D 机械包络校验。
  4. **LCSC 编号核验教训**：`C106225` 在立创库中实际返回 `0201` 电阻（`RC0201FR-0710KL`）而非电容，证明 AI Agent 调用 `getByLcscIds` 后必须强制校验器件类型/容阻值与封装字段，禁止凭记忆假定料号。
