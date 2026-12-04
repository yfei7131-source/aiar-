# ZYD HALO SW-02｜功能差距矩阵、待输入清单与门禁建议

- **执行窗口**：`03_SW`（分支 `agent/sw-02`，继承 SW-01 `d53a5c2cc24e29cb75b2716b903b74355d57b23a`，管理锚点 `f5246ac7ec02c99c6141a1f518358347410feaa0`）
- **状态基线**：`NOT FROZEN / NOT FOR FAB`，全部 38 项门禁维持原管理状态（6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED），D08 未批准。

---

## 1. SW-02 核心交付与能力差距矩阵

| 领域 / 需求 | SW-01 基线 (`d53a5c2`) | SW-02 当前状态 (`agent/sw-02`) | 验证结论 | 与 A0/A1 正式产品差距 |
|---|---|---|---|---|
| **协议兼容适配 (`zyd.halo.device_protocol`)** | 固定 v1.0.0 握手与基础请求 | 支持 `1.0.0..1.9.0` 向后兼容协商、忽略可选新增字段、拒绝不兼容大版本 (`1003`)、完整错误码目录 (`0`, `1001`–`1604`)，**未新增私有字段** | **PASS**（12/12 v1.0.0 向量回归） | 待 `02_FW` 发布新 v1.x 协议候选后增量联调（`WAIT_FW02_PROTOCOL_CANDIDATE`） |
| **流控与异常恢复** | 基础单轮超时/断连报错 | 单并发流控背压 (`1202 ERR_DEVICE_BUSY`)、BLE 2048B/512B 边界强校验、队列满 (`1204`) 中断恢复、`session.heartbeat` 丢包计数、`[500,1000,2000,4000,5000]ms` 退避重连、`1104` 过期 epoch 自动恢复、`voice/ai.cancel` | **PASS**（Agent 2 模拟器实测） | 真机 BLE 5.0 2M MTU 分片（4 字节分片头）与射频抖动待 A0 实板验证 |
| **四电池与 6 区温控状态展示** | 仅显示单一聚合电量百分比 | 完整解析 4 槽位 (`right/left` × `base/detachable`)、热插拔 `BASE_ONLY_DERATED`、`hw_prot_flags` 位解码 (`OV/UV/OC/SC/REV_BLOCK/WET_CUTOFF`)、6 区温控状态机、**显式标记未装入/缺失/未冻结为“未知/不可测”** | **PASS**（单元测试 + 模拟器热插拔/温控/湿态故障 E2E + Flutter Widget 测试） | 4 电芯与 2 颗 `BQ27427` 电量计实际硬件映射待 `00_SYS` 发布 `contracts/HARDWARE_INTERFACE.json`（`WAIT_HARDWARE_INTERFACE`） |
| **音频采集 → 授权 AI → 语音反馈** | 可复现 WAV 样本 + Mock/Live 适配 | 新增原始 WAV 上传接口 (`POST /api/audio/upload`)、内存临时 TTS 语音反馈回放 (`GET /api/audio/playback/{id}`, `Cache-Control: no-store`, purge 后即 404)、显式权限门禁、凭据日志脱敏 (`runtime/security.py`) | **PASS**（Mock 端到端）/ **BLOCKED**（真实云端模型无授权 Key） | 手机端原生实时麦克风录音插件、云端授权密钥配置与真机端到端时延待补齐 |
| **凭据安全与日志脱敏** | 环境变量读取，未提交密钥 | 新增全链路 `sanitize_text`/`sanitize_obj` 脱敏（Bearer/AIza/sk-/token/passphrase/proof_hmac 全部 `[REDACTED]`），无授权 Key 零外呼不触发付费服务 | **PASS**（单元测试 + 脱敏证据校验） | 移动端真机接入 OS Keychain/Keystore（iOS Keychain / Android Keystore）待真机阶段集成 |
| **Android 构建与实机测试** | arm64 debug APK 构建通过 | SW-02 arm64 debug APK 重新编译通过 + `aapt2`/`apksigner` v2 签名核验，新增 Kotlin 对称 `MethodChannel` | **PASS（仅构建）** / **BLOCKED（无实体手机与模拟器）** | 需真实 Android 手机（USB `adb`）与实体 BLE 联调 |
| **iOS 增量静态检查** | 仅保留 `ios/` 工程模板 | 单次增量静态检查通过：`flutter analyze` 0 问题、`Info.plist` 仅含前台所需权限且无虚构 `UIBackgroundModes`、Dart/Android/iOS 四方法通道 100% 对称 | **PASS（仅静态检查）** / **BLOCKED（无 macOS/Xcode 签名构建）** | 需 macOS + Xcode + Apple 签名证书 + 真机 iPhone 实测 |

---

## 2. G01–G12 最终必交付功能差距对照（SW-02 诚实边界）

> 继承红线：G01–G12 为最终必交付产品范围，A0 优先无显示闭环，本轮不提前伪造或堆砌不可运行的 G01–G12 全量模块。

| 目标能力 | 当前 SW-02 状态 | 对应接口/代码 | 剩余阻塞 / 后续里程碑 |
|---|---|---|---|
| **一键 AI 语音对话 & 音频反馈（核心闭环）** | **已实现闭环（模拟设备 + 本地 WAV + Mock/可替换 Live 接口）** | `runtime/orchestrator.py`, `runtime/audio.py`, `runtime/ai_adapter.py` | 缺授权云端 API Key (`WAIT_AUTHORIZED_API_KEY`) 与 A0 真机 BLE/I2S 音频 |
| **设备管理、连接恢复与四电池/温控观测** | **已实现（模拟器实测，未冻结/不可测项显式标注）** | `runtime/protocol_fw01.py`, `mobile/lib/ui/home_screen.dart` | 缺 `contracts/HARDWARE_INTERFACE.json` 与实体 A0 硬件 |
| **隐私控制、权限与一键删除** | **已实现（零落盘 + 脱敏 + 删除回执）** | `runtime/privacy.py`, `runtime/security.py` | 摄像头物理隐私 LED 硬件互锁 (`privacy_hw_interlock_verified`) 待实板验证 |
| **视觉识别 (`vision`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | 依赖 Wi-Fi 媒体通道联调 + 隐私 LED 互锁验证 + 授权多模态模型 Key |
| **实时/分句翻译 (`translation`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | 依赖流式 ASR/翻译服务与真机低延迟测试 |
| **会议纪要 (`meeting_minutes`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | 依赖持续音频流 (`wifi_media`) 与显式长时录制同意机制 |
| **个人记忆 (`memory`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | 依赖端云加密存储方案与用户可导出/可撤销隐私策略评审 |
| **步行导航 (`navigation`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | 依赖移动端定位授权与地图 SDK 集成 |
| **双目全彩透明 AR 显示 (`ar_display`)** | **预留契约 (`RESERVED_NOT_IMPLEMENTED`)** | `runtime/extensions.py`, `reserved_interfaces.dart` | A0 无显示优先；A1 光学硬件与 `OPT_DET` 独立推进（本窗口不触碰光学仓库） |

---

## 3. 明确待输入清单（Cross-Window Handoff）

1. **`WAIT_BASELINE_LOCK`**（Owner: `00_SYS`）：`contracts/BASELINE_LOCK.json`（确认 R3 SNAP-0 / SNAP-1 锁定基线）。
2. **`WAIT_HARDWARE_INTERFACE`**（Owner: `00_SYS`）：`contracts/HARDWARE_INTERFACE.json`（明确 4 电芯与 2×`BQ27427` 观测映射、6 区 NTC 映射、隐私 LED 互锁反馈信号、A0/A1 `OPT_DET`/`EXT_ID` 定义）。
3. **`WAIT_FW02_PROTOCOL_CANDIDATE`**（Owner: `02_FW`）：若 `02_FW` 在 R3 发布新版向后兼容 `DEVICE_PROTOCOL.json`（如 `v1.1.0`）及更新测试向量，请提供精确 commit + SHA-256 供 `03_SW` 增量联调与旧版本回归。
4. **`WAIT_FINAL_REGRESSION`**（Owner: `00_SYS` / `01_QA` / `02_FW`）：FINAL 硬件候选与协议锁定后，按影响范围执行最终回归。
5. **`WAIT_AUTHORIZED_API_KEY`**（Owner: 负责人本地环境）：在本地环境变量配置授权 `GEMINI_API_KEY` 或 `OPENAI_API_KEY` 以执行真实模型连通性验证。
6. **`WAIT_PHYSICAL_ANDROID_AND_IOS_MACOS`**（Owner: 测试环境）：连接实体 Android 手机完成 APK 安装实跑；在 macOS/Xcode 签名环境中完成 iOS 原生构建与真机测试；待 A0 实体板就绪后执行真机 BLE 联调。

---

## 4. 门禁建议（不自行变更 38 项门禁状态）

- **建议维持**：全项目 `NOT FROZEN / NOT FOR FAB`，38 项硬件/系统门禁保持原管理状态不变（SW-02 主机及模拟器测试不可替代真机或实体硬件门禁）。
- **软件侧就绪评估**：SW-02 已满足 R3 阶段 A（兼容适配/流控/异常恢复）与阶段 C（基于 v1.0.0 的四电池/温控/不可测展示、音频→AI→语音闭环、脱敏安全、Android 构建与 iOS 静态对称检查）的**主机与模拟器可验证项**；真实云端 API、Android 实体机、iOS 原生构建、A0 实体眼镜与 `00/02` 新增 R3 契约联调均明确标记 `BLOCKED` / `WAIT_*`，不虚报通过。
