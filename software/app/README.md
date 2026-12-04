# ZYD HALO SW-02｜APP 与 AI 闭环及 FW-02 v1.1.0 正式联调（INT-02-CR01-R5-R6-R3-IC01）

- **执行窗口 / 独立分支**：`03_SW` · `agent/sw-02`（候选 PR #10，禁止自动合并 `main`）
- **独立成果目录**：`software/app/`（不复制 FW 源码，不修改 `interfaces/device_protocol/`、正式硬件工程或独立光学仓库）
- **基线与锚点**（机读清单见 [BASELINE_AND_DEPENDENCIES.json](BASELINE_AND_DEPENDENCIES.json)）：
  - 中央管理基线：`aiar-` `main` @ `81b03afa7c0262f8b7ad2db6edc483978b0614c8`（前序锚点 `f5246ac7ec02c99c6141a1f518358347410feaa0`）
  - 继承历史：`agent/sw-01` @ `d53a5c2cc24e29cb75b2716b903b74355d57b23a`（PR #5）→ `agent/sw-02` R3 首批 @ `25aa20bb151f396937a6b3b458f42ab0142330c1`（PR #10）
  - 当前协议依赖（唯一维护者 `02_FW`）：`agent/fw-02` @ `9220772352e0f7f7c3b9caadd58e714fa74ac4a1`（`zyd.halo.device_protocol` **`v1.1.0`**，SHA-256 `d4f598a367a5061315ee472fc82a32e59412d0d9030061ca34967a9407655f0a`，向后兼容 `agent/fw-01` `v1.0.0` @ `d1ba1449fa435f36ee101dd908352f36471622d5`；**零新增私有字段**）

---

## 1. IC01 相对 R3 首批的核心增量联调成果

1. **FW-02 `v1.1.0` 真实协议适配与双向向后兼容（[protocol_fw01.py](runtime/protocol_fw01.py)）**：
   - `hello` 协商 `1.1.0`（请求 `a0_voice`, `a0_4bat_telemetry`, `a0_dfu_v1_1`, `a0_audio_flow_control`），`auth.verify` 按 `negotiated_version` 签名 HMAC；连接旧版 `agent/fw-01` `v1.0.0` 模拟器时自动降级为 `1.0.0` 并完整跑通端到端链路。
   - 对齐 `DEVICE_PROTOCOL.json` v1.1.0 全部 **47 个错误码**（新增 `1509`–`1511`、`1605`–`1609`）与 **16 个结构化故障码**（`2001`–`2016`），由 `GET /api/protocol/errors` 统一暴露。
2. **音频传输帧元数据与信用窗口流控**：
   - `voice.audio.chunk` 按 v1.1.0 规范发送 0-based `chunk_seq` / `frame_seq`、`frame_timestamp_ms`、`format`、`byte_length`、`frame_error`；消费 `flow_control`（`credits_granted` / `credits_remaining` / `rx_buffer_pct` / `backpressure`）。
   - 完整联调 `1510 ERR_AUDIO_FLOW_CONTROL_PAUSE`、`1511 ERR_AUDIO_LENGTH_MISMATCH`、`1509 ERR_AUDIO_SEQ_GAP`、`1202 ERR_DEVICE_BUSY`、`1204 ERR_QUEUE_FULL` 中断恢复与 `voice/ai.cancel`。
3. **四电池与 6 区温控 v1.1.0 可观测性与硬件故障透出（零伪造实测）**：
   - 严格解析 `telemetry_capability`、`unknown_channel_mask`、`soc_source`、单芯 `measurement_state` / `valid_mask` / `hw_prot_observable` / `charger_state` / `fault_codes` 及温控 `sensor_validity_mask`。
   - 当 `measurement_state == "unavailable"`、`valid_mask` 对应位为 0 或 I2C `0x55` 冲突时，强制屏蔽过期/原始占位电压与 SOC（置 `None` 并标记 `UNKNOWN_UNMEASURABLE`），并在状态与 APP UI 中透出结构化故障码 `2011`（I2C 0x55 冲突）、`2012`（不可测通道）、`2013`（BMI270 电平域故障）、`2001/2009/2016` 等。
4. **DFU v1.1.0 能力协商、分片校验与失败回滚闭环**：
   - 新增运行时与 HTTP 接口：`GET /api/device/dfu/capabilities`、`GET /api/device/dfu/status`、`POST /api/device/dfu/stage` 及 Flutter APP「DFU 模拟自检」入口。
   - 实测覆盖 `1604`（I2C 故障/低电安全锁闭）、`1605`（乱序分片拒绝）、`1603`（SHA-256 不匹配 → `FAILED_RECOVERED` 且 `rollback_armed=true`）以及多片 `ota.prepare` → `ota.chunk`（`wifi_media`）→ `ota.commit` → `ota.rollback_confirm` 成功闭环；全程显式保留 `usbc_physical_transport_verified=false`（`NOT_FROZEN`）。
5. **凭据安全、零默认落盘与双端边界**：
   - 继承全链路脱敏（[security.py](runtime/security.py)）与内存临时音频回放（purge 后即 404）；无授权 API Key 时云端模型严格标记 `BLOCKED` 且零网络外呼。
   - `mobile/android/` 与 `mobile/ios/` 原生代码零冗余改动；因更新了 `mobile/lib/` Dart v1.1.0 联调模型与 UI（`0.2.1+3`），对应重新验证了 `flutter analyze`、`flutter test`、Web 构建及 `arm64-v8a` Debug APK 一致性构建与 v2 签名。

---

## 2. 运行与可复现验证指南

```powershell
# 1. 启动 02_FW v1.1.0 模拟眼镜 + SW-02 IC01 伴侣运行时（Web UI: http://127.0.0.1:8780/）
cd software\app
.\start_app.ps1 -WithSimulator

# 2. 一键执行 21 项 Python 测试（10 单元 + FW-02 v1.1.0 18/18 共享向量 + E2E/DFU + FW-01 v1.0.0 降级兼容 + 真实模型阻塞检查）与 iOS 静态对称检查
python tests\generate_evidence.py

# 3. 独立检查真实云端模型连通性（无授权 Key 返回退出码 2 且状态 BLOCKED，零网络外呼）
python -m runtime.cli live-check --provider gemini

# 4. Flutter 静态检查、测试与构建（Windows 中文路径请通过 ASCII junction 执行）
cd software\app\mobile
flutter analyze --no-pub
flutter test --no-pub --reporter expanded
flutter build web --no-pub --no-wasm-dry-run
flutter build apk --debug --target-platform android-arm64 --no-pub
```

---

## 3. IC01 验证结果（PASS / BLOCKED / WAIT_INPUT）

详见 [evidence/verification_summary.json](evidence/verification_summary.json) 与 [FUNCTIONAL_GAP_MATRIX.md](FUNCTIONAL_GAP_MATRIX.md)：

| 验证项 | 状态 | 实际证据 |
|---|---|---|
| Python 单元测试（隐私/脱敏/WAV/47错误码/16故障码/v1.1.0 `valid_mask` 不可测/DFU解析/6预留接口） | **PASS** (10/10) | [evidence/sw02_python_tests.txt](evidence/sw02_python_tests.txt) |
| 02_FW `v1.1.0` 全量共享协议向量 (`TV-01`–`TV-18`, commit `92207723`) | **PASS** (18/18) | [evidence/sw02_python_tests.txt](evidence/sw02_python_tests.txt) |
| 02_FW `v1.1.0` 模拟器联调 E2E（音频流控 `1509/1510/1511`、不可测与 `2011/2012/2013` 故障码、DFU `1603/1604/1605` 恢复与提交、退避重连/`1104`、HTTP WAV 上传回放清理） | **PASS** (8/8) | [evidence/sw02_e2e_trace.json](evidence/sw02_e2e_trace.json) |
| 02_FW `v1.0.0` 旧版模拟眼镜向后兼容降级回归 (`agent/fw-01` @ `d1ba1449`) | **PASS** (1/1) | [evidence/sw02_python_tests.txt](evidence/sw02_python_tests.txt) |
| 真实三进程联调冒烟（`02_FW` v1.1.0 模拟器 + `SW-02 IC01` Runtime + 编译版 Flutter Web UI） | **PASS** | [evidence/live_launch_smoke.json](evidence/live_launch_smoke.json) |
| Flutter 静态分析 & Controller/Widget 单元测试（含 v1.1.0 DFU & 2012 故障码显示） | **PASS** (0 issues, 5/5) | [evidence/flutter_analyze.txt](evidence/flutter_analyze.txt), [evidence/flutter_test.txt](evidence/flutter_test.txt) |
| Flutter Web 编译（匹配 `0.2.1+3` Dart 变更） | **PASS** | [evidence/flutter_build_web.txt](evidence/flutter_build_web.txt) |
| Android `arm64-v8a` Debug APK 一致性构建与 v2 签名核验（仅构建，非实机通过） | **PASS（仅构建）** (`77,451,845B`, `versionName=0.2.1/code=3`, v2 签名通过, SHA-256 `e45f0221...`) | [evidence/flutter_build_apk.txt](evidence/flutter_build_apk.txt), [evidence/apk_badging.txt](evidence/apk_badging.txt), [evidence/apk_signature.txt](evidence/apk_signature.txt) |
| iOS 增量静态检查（`ios/` 原生文件零改动，`Info.plist` 与三端通道 100% 对称） | **PASS（仅静态）** | [evidence/ios_static_symmetry_check.json](evidence/ios_static_symmetry_check.json) |
| 独立真实云端 AI 模型调用（Gemini / OpenAI-compatible） | **BLOCKED**（`WAIT_AUTHORIZED_API_KEY`，零外呼无伪造） | [evidence/live_model_report.json](evidence/live_model_report.json) |
| Android 实体手机 & 模拟器运行测试 | **BLOCKED**（`adb devices` 为空且无模拟器） | [evidence/adb_devices.txt](evidence/adb_devices.txt) |
| iOS 原生 Xcode 构建、签名与真机运行 | **BLOCKED**（Windows 主机无 macOS/Xcode 环境） | [evidence/ios_static_symmetry_check.json](evidence/ios_static_symmetry_check.json) |
| A0 实体眼镜 BLE / 物理 USB-C DFU 实测 | **BLOCKED**（`NOT_FROZEN` 且无实体 A0 硬件） | [evidence/verification_summary.json](evidence/verification_summary.json) |
| IC01-3 基于正式 SNAP-1 / FINAL 硬件接口的受影响项回归 | **WAIT_INPUT**（`WAIT_SNAP1_BASELINE_LOCK`, `WAIT_SNAP1_HARDWARE_INTERFACE`, `WAIT_FINAL_REGRESSION`） | [BASELINE_AND_DEPENDENCIES.json](BASELINE_AND_DEPENDENCIES.json) |
