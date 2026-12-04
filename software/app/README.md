# ZYD HALO SW-02｜APP 与 AI 闭环升级版（INT-02-CR01-R5-R6-R3）

- **执行窗口 / 独立分支**：`03_SW` · `agent/sw-02`（候选 PR，禁止自动合并 `main`）
- **独立成果目录**：`software/app/`（不复制 FW 源码，不触碰正式硬件或独立光学仓库）
- **基线与锚点**（机读清单见 [BASELINE_AND_DEPENDENCIES.json](BASELINE_AND_DEPENDENCIES.json)）：
  - 管理锚点：`aiar-` `main` @ `f5246ac7ec02c99c6141a1f518358347410feaa0`
  - 继承基线：`agent/sw-01` @ `d53a5c2cc24e29cb75b2716b903b74355d57b23a`（PR #5）
  - 协议依赖（唯一维护者 `02_FW`）：`agent/fw-01` @ `d1ba1449fa435f36ee101dd908352f36471622d5`（`zyd.halo.device_protocol` v`1.0.0`，SHA-256 `0349897f...`，支持向后兼容 `1.0.0..1.9.0` 协商；**未经 02 确认未新增任何私有字段**）

---

## 1. SW-02 相对 SW-01 的核心增量升级

1. **协议向后兼容适配、流控与异常恢复（[protocol_fw01.py](runtime/protocol_fw01.py)）**：
   - `1.0.0..1.9.0` 协商与未知可选字段忽略、大版本不匹配 (`1003`) 明确拒绝、完整错误码目录 (`0`, `1001`–`1604`) 映射与重试属性。
   - **流控**：单并发交互锁与背压 (`1202 ERR_DEVICE_BUSY`)、BLE 控制包体 ≤2048B / 内联音频 ≤512B / 文本 ≤512 UTF-8 字节强校验、设备队列满 (`1204 ERR_QUEUE_FULL`) `interrupt` 优先级恢复。
   - **异常恢复**：`session.heartbeat` 丢包计数（阈值 3）、按协议规范 `[500, 1000, 2000, 4000, 5000] ms` 退避重连、`1104 ERR_STALE_SESSION_EPOCH` 自动重握恢复、`voice.request.cancel` / `ai.result.cancel`。
2. **四电池与 6 区温控完整状态展示（明确不可测/未知）**：
   - [protocol_port.py](runtime/protocol_port.py) + [protocol_fw01.py](runtime/protocol_fw01.py) + Flutter「四电池/温控」页（[home_screen.dart](mobile/lib/ui/home_screen.dart)）完整呈现 `right_base` / `right_detachable` / `left_base` / `left_detachable`、`hw_prot_flags` 位解码 (`OV/UV/OC/SC/REV_BLOCK/WET_CUTOFF`)、热插拔 `BASE_ONLY_DERATED`、`3200 mV` 软件截止线与 6 区温控状态机。
   - **严禁伪造读数**：未装入电池强制标为 `ABSENT_UNMEASURABLE`（`未装入/不可测`，不显示过期电压/SOC）；未映射或缺失读数标为 `UNKNOWN_UNMEASURABLE`；未冻结仿真数据显式标为 `SIMULATOR_TELEMETRY` 且注明 `HW-DEP-03` 待 `contracts/HARDWARE_INTERFACE.json`。
3. **音频采集 → 授权 AI 调用 → 语音反馈端到端与凭据脱敏**：
   - 新增原始 WAV 上传入口 `POST /api/audio/upload` 与内存临时语音反馈接口 `GET /api/audio/playback/{request_id}`（`Cache-Control: no-store`，`DELETE /api/privacy/purge` 后立即 404）。
   - 新增全链路日志与错误脱敏模块 [security.py](runtime/security.py)，自动屏蔽 `Bearer`、`AIza...`、`sk-...`、`token`、`passphrase`、`proof_hmac`、`shared_secret`；未配置授权 API Key 时真实云端模型调用严格返回 `BLOCKED` 且零外呼，绝不触发未授权付费服务。
4. **双平台原生通道对称性与 iOS 单次增量静态检查**：
   - 建立 Dart（[native_platform_channel.dart](mobile/lib/services/native_platform_channel.dart)）、Android（[MainActivity.kt](mobile/android/app/src/main/kotlin/com/zydhalo/zyd_halo_app/MainActivity.kt)）、iOS（[AppDelegate.swift](mobile/ios/Runner/AppDelegate.swift)）四方法对称通道 `com.zydhalo.zyd_halo_app/device_bridge`，诚实声明 `native_ble_implemented=false`、`background_execution_supported=false`。
   - 自动化静态检查 [check_ios_android_symmetry.py](tests/check_ios_android_symmetry.py) 校验 `Info.plist` 权限、无虚构 `UIBackgroundModes` 及三端方法 100% 对称。

---

## 2. 运行与可复现验证指南

```powershell
# 1. 启动 Agent 2 模拟眼镜 + SW-02 伴侣运行时（Web UI: http://127.0.0.1:8780/）
cd software\app
.\start_app.ps1 -WithSimulator

# 2. 一键执行 SW-02 Python 单元测试 + Agent 2 v1.0.0 12项向量回归 + SW-02 E2E + 真实模型阻塞检查 + iOS 静态对称检查
python tests\generate_evidence.py

# 3. 独立检查真实云端模型连通性（无授权 Key 返回退出码 2 且状态 BLOCKED，零网络外呼）
python -m runtime.cli live-check --provider gemini

# 4. Flutter 静态检查、测试与构建（Windows 中文路径请通过 ASCII junction 执行）
cd software\app\mobile
flutter analyze
flutter test
flutter build web --no-wasm-dry-run
flutter build apk --debug --target-platform android-arm64
```

---

## 3. 验证结果（PASS / FAIL / BLOCKED / NOT_RUN）

详见 [evidence/verification_summary.json](evidence/verification_summary.json) 与 [FUNCTIONAL_GAP_MATRIX.md](FUNCTIONAL_GAP_MATRIX.md)：

| 验证项 | 状态 | 实际证据 |
|---|---|---|
| Python 单元（隐私/日志脱敏/四电池不可测/WAV/ASR/TTS/AI/6项预留接口） | **PASS** (9/9) | [evidence/sw02_python_tests.txt](evidence/sw02_python_tests.txt) |
| Agent 2 v1.0.0 共享协议向量回归 (`TV-01`–`TV-12`, commit `d1ba144`) | **PASS** (12/12) | [evidence/sw02_python_tests.txt](evidence/sw02_python_tests.txt) |
| Agent 2 模拟眼镜 SW-02 E2E（四电池热插拔/温控湿态故障/流控背压/退避重连/1104恢复/WAV上传回放/清理） | **PASS** (7/7) | [evidence/sw02_e2e_trace.json](evidence/sw02_e2e_trace.json) |
| 真实进程联调冒烟（Flutter Web UI + FastAPI Runtime + Agent 2 模拟器） | **PASS** | [evidence/live_launch_smoke.json](evidence/live_launch_smoke.json) |
| Flutter 静态分析 & Controller/Widget 单元测试 | **PASS** (0 issues, 5/5) | [evidence/flutter_analyze.txt](evidence/flutter_analyze.txt), [evidence/flutter_test.txt](evidence/flutter_test.txt) |
| Flutter Web 编译 | **PASS** | [evidence/flutter_build_web.txt](evidence/flutter_build_web.txt) |
| Android arm64 Debug APK 构建与 v2 签名核验（仅构建） | **PASS（仅构建）** (`77,443,637B`, `versionName=0.2.0/code=2`, v2 签名通过, SHA-256 `e3a30256...`) | [evidence/flutter_build_apk.txt](evidence/flutter_build_apk.txt), [evidence/apk_badging.txt](evidence/apk_badging.txt), [evidence/apk_signature.txt](evidence/apk_signature.txt) |
| iOS 增量静态检查（`flutter analyze` + `Info.plist` + 三端通道对称性） | **PASS（仅静态）** | [evidence/ios_static_symmetry_check.json](evidence/ios_static_symmetry_check.json) |
| 独立真实云端 AI 模型调用（Gemini / OpenAI-compatible） | **BLOCKED**（未配置授权 API Key，脱敏无外呼无伪造） | [evidence/live_model_report.json](evidence/live_model_report.json) |
| Android 实体手机 & 模拟器运行测试 | **BLOCKED**（`adb devices` 为空且无模拟器） | [evidence/adb_devices.txt](evidence/adb_devices.txt) |
| iOS 原生 Xcode 构建、签名与真机运行 | **BLOCKED**（Windows 主机无 macOS/Xcode 环境） | [evidence/ios_static_symmetry_check.json](evidence/ios_static_symmetry_check.json) |
| A0 实体眼镜 BLE / 硬件实测 | **BLOCKED**（A0 硬件未冻结且无实板） | [evidence/verification_summary.json](evidence/verification_summary.json) |
| `00_SYS` 新硬件接口 / `02_FW` 新 v1.x 协议候选 / FINAL 回归 | **NOT_RUN** (`WAIT_HARDWARE_INTERFACE`, `WAIT_FW02_PROTOCOL_CANDIDATE`, `WAIT_FINAL_REGRESSION`) | [BASELINE_AND_DEPENDENCIES.json](BASELINE_AND_DEPENDENCIES.json) |
