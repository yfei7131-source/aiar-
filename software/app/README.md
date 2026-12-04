# ZYD HALO SW-01｜手机 APP 与 AI 最小功能闭环

- **独立成果目录**：`software/app/`
- **交付分支**：`agent/sw-01`（候选 PR，不直接合并 `main`）
- **基线提交**：`aiar-` `main` @ `1474a0d8cefc4644b0863ddca523eb2dde71a8f3`
- **协议依赖（唯一维护者 Agent 2 / FW-01）**：
  - 分支：`agent/fw-01`
  - Commit：`d1ba1449fa435f36ee101dd908352f36471622d5`（协议首次引入 `17ef1b41818a57d1440b8a3f7b60c5cddb3b4615`，字节级一致）
  - 协议：`interfaces/device_protocol/DEVICE_PROTOCOL.json`（`zyd.halo.device_protocol` v`1.0.0`，`a0-candidate`）
  - 校验清单与 SHA-256 见 [PROTOCOL_DEPENDENCY.json](PROTOCOL_DEPENDENCY.json)。本目录不修改、不另建独立设备协议。

---

## 1. 技术栈与 Windows 本地可验证范围

| 层级 | 技术栈 | 选型依据 | Windows 本地可验证范围 |
|---|---|---|---|
| **双平台手机 APP** | **Flutter 3.47 / Dart 3.13** (`software/app/mobile/`) | 单一代码库同时面向 iOS 与 Android，具备类型安全状态管理与组件测试 | `flutter analyze`、`flutter test`、Flutter Web 本地运行、Android arm64 debug APK 构建与签名核验 |
| **本地伴侣运行时与 AI/音频适配层** | **Python 3.14 + FastAPI + Uvicorn + httpx** (`software/app/runtime/`) | API 密钥隔离在本地环境变量中（绝不打包进 APK 或提交 Git），直接对接 Agent 2 模拟眼镜 TCP/HTTP 通道并托管 Web UI | 完整单元测试、Agent 2 模拟眼镜真实进程 E2E 闭环、12 项共享协议向量验证、真实模型凭据/阻塞检查 |

> **严格边界声明**：Windows 主机测试、Flutter Web 运行与 Android APK 构建**不等同于** Android 模拟器实跑、iOS 真机运行或 A0 实体眼镜 BLE 联调通过。不虚构 iOS 后台保活、系统级远程控制、BLE 吞吐量或真机兼容性。

---

## 2. 已实现核心闭环与模块结构

```text
software/app/
  PROTOCOL_DEPENDENCY.json      # Agent 2 协议 commit/版本/SHA-256 依赖声明
  .env.example                  # 本地环境变量模板（不含任何真实密钥）
  start_app.ps1                 # 一键启动伴侣运行时（可选 -WithSimulator 联动 Agent 2 模拟器）
  runtime/
    config.py                   # 环境变量配置与凭据存在性检查（绝不记录密钥值）
    privacy.py                  # 显式权限管理、默认零落盘临时内存存储、一键删除与回执
    audio.py                    # 16kHz 16-bit PCM WAV 样本生成/校验、ASR 适配接口、TTS WAV 输出接口
    ai_adapter.py               # 可替换 AI 模型适配层（mock_deterministic / gemini / openai_compatible）
    protocol_port.py            # 应用内部协议无关设备端口抽象
    protocol_fw01.py            # 对接 Agent 2 v1.0.0 协议的 TCP NDJSON + HTTP 客户端适配器
    extensions.py               # 预留的 6 项扩展接口契约（仅返回 RESERVED_NOT_IMPLEMENTED）
    orchestrator.py             # 完整 AI 交互状态机、超时/取消/错误处理与临时音频自动清理
    server.py / cli.py          # Loopback HTTP + WebSocket API、Web UI 托管与 CLI 入口
  mobile/                       # Flutter iOS / Android / Web 双平台 APP 源码与测试
  tests/
    test_unit_core.py           # 权限/隐私/WAV/ASR/TTS/AI适配器/预留接口单元测试
    test_e2e_pipeline.py        # 对接 Agent 2 真实模拟眼镜的 E2E 测试 + 12 项共享协议向量
    test_live_model.py          # 独立真实模型调用测试（无密钥严格返回 BLOCKED）
    generate_evidence.py        # 自动化测试与证据导出脚本
  evidence/                     # 实际运行日志与结构化验收证据
```

### 完整 AI 交互链路
1. **模拟眼镜发起请求**：`GET /v1/discovery` → `ble_control` TCP NDJSON `hello` + HMAC-SHA256 `auth.challenge`/`auth.verify` → 读取四电池/温控状态 → 同步麦克风授权 → `POST /v1/sim/button {"action":"short_press"}` 触发 `event.button.pressed` → 遵循 BLE 带宽隔离规则开启 `opus_16k`（≤16kbps、单片 ≤512B）短语音控制流。
2. **APP 接收与音频管线**：校验 16kHz PCM WAV 可复现音频样本（头部、RMS 能量、频域特征）→ `ASRAdapter` 转写文本（静音/损坏音频直接报错拦截）。
3. **可替换 AI 模型调用与容错**：通过 `AIModelRegistry` 调用当前激活模型，强制 `asyncio.wait_for` 超时与取消控制；实时模式缺少环境变量密钥时明确返回 `BLOCKED`，绝不回退或伪造成功回答。
4. **结果处理、语音输出与回传模拟设备**：生成精简文本（按 BLE ≤512 UTF-8 字节安全截断）并由 `LocalPcmTTSAdapter` 合成 16kHz PCM WAV 语音输出 → 通过 `ai.result.deliver` 回传 Agent 2 模拟眼镜 → 接收 `accepted: true`、`rendered_modality: "audio_tts"` 与异步 `event.ai.playback_done` 事件 → `finally` 块立即清零并释放临时输入音频缓冲。

### 预留扩展接口（SW-01 不提前实现 G01–G12）
在 Python 运行时（`runtime/extensions.py`）与 Flutter 端（`mobile/lib/services/reserved_interfaces.dart`）双端均预留以下 6 项类型化接口，调用统一返回 `RESERVED_NOT_IMPLEMENTED`：
- 视觉识别 (`vision`) · 翻译 (`translation`) · 会议纪要 (`meeting_minutes`) · 记忆 (`memory`) · 导航 (`navigation`) · AR 显示 (`ar_display`)

---

## 3. 安全与隐私约束

- **密钥管理**：`GEMINI_API_KEY` / `OPENAI_API_KEY` 仅从本地环境变量或未跟踪的 `.env` 读取，严禁提交至 GitHub。
- **默认零落盘**：音频、图像与个人交互记录默认仅存内存临时缓冲区（`disk_persistence_enabled = false`），每次请求结束后立即擦除原始输入音频缓冲。
- **显式授权与删除**：`device_link`、`microphone`、`audio_upload`、`cloud_ai` 默认全为关闭；`camera_reserved` / `location_reserved` 在 SW-01 禁止启用；调用 `DELETE /api/privacy/purge` 或 UI 删除按钮即刻清空内存记录与缓冲并返回 `DeletionReceipt`。

---

## 4. 快速启动与自动化测试

```powershell
# 1. 启动 Agent 2 模拟眼镜 + SW-01 伴侣运行时（若已构建 Flutter Web，访问 http://127.0.0.1:8780/）
cd software\app
.\start_app.ps1 -WithSimulator

# 2. 运行 Python 单元测试 + Agent 2 模拟设备 E2E（含 12 项共享向量）+ 真实模型检查
python -m unittest tests.test_unit_core tests.test_e2e_pipeline tests.test_live_model -v

# 3. 单独运行真实模型连通性检查（未设置 API 密钥时退出码为 2 且状态为 BLOCKED）
python -m runtime.cli live-check --provider gemini

# 4. 运行 Flutter 静态检查、单元测试与构建（Windows 中文路径请通过 ASCII junction 执行）
cd software\app\mobile
flutter analyze
flutter test
flutter build web
flutter build apk --debug --target-platform android-arm64
```

---

## 5. 验收与分平台验证记录

| 验证项 | 状态 | 实际证据 |
|---|---|---|
| Python 核心单元测试（权限/隐私/WAV/ASR/TTS/AI/6项预留接口） | **PASS** (6/6) | [evidence/python_tests.txt](evidence/python_tests.txt) |
| Agent 2 共享协议测试向量（`TV-01`–`TV-12`，commit `d1ba144`） | **PASS** (12/12) | [evidence/python_tests.txt](evidence/python_tests.txt) |
| Agent 2 模拟眼镜 E2E（连接/正常闭环/断连重连/失败/模型超时/清理） | **PASS** (5/5) | [evidence/e2e_agent2_trace.json](evidence/e2e_agent2_trace.json) |
| 真实进程联调冒烟（Flutter Web UI + FastAPI Runtime + Agent 2 模拟器） | **PASS** | [evidence/live_launch_smoke.json](evidence/live_launch_smoke.json) |
| Flutter 静态分析 & Widget/Controller 测试 | **PASS** (0 issues, 4/4 tests) | [evidence/flutter_analyze.txt](evidence/flutter_analyze.txt), [evidence/flutter_test.txt](evidence/flutter_test.txt) |
| Flutter Web 编译 | **PASS** | [evidence/flutter_build_web.txt](evidence/flutter_build_web.txt) |
| Android arm64 Debug APK 构建与签名核验（仅构建，未安装运行） | **PASS（仅构建）** (`77,421,913B`, v2 签名通过, `minSdk 24 / targetSdk 36 / arm64-v8a`) | [evidence/flutter_build_apk.txt](evidence/flutter_build_apk.txt), [evidence/apk_badging.txt](evidence/apk_badging.txt), [evidence/apk_signature.txt](evidence/apk_signature.txt) |
| 独立真实 AI 模型调用测试（Gemini / OpenAI-compatible） | **BLOCKED**（未配置 API 密钥，无伪造响应） | [evidence/live_model_report.json](evidence/live_model_report.json) |
| Android 模拟器运行测试 | **BLOCKED**（本机未安装 Android Emulator，`adb devices` 为空） | [evidence/verification_summary.json](evidence/verification_summary.json) |
| iOS 真机构建与实测 | **BLOCKED**（Windows 主机无法运行 Xcode/签名；保留 `mobile/ios/` 工程） | [evidence/verification_summary.json](evidence/verification_summary.json) |
| A0 实体眼镜 BLE / 音频 / 硬件联调 | **BLOCKED**（A0 硬件尚未冻结及流片） | [evidence/verification_summary.json](evidence/verification_summary.json) |

## 6. 剩余阻塞项

1. **真实云端模型 API 凭据缺失**：本地环境未设置 `GEMINI_API_KEY` / `OPENAI_API_KEY`，真实模型调用当前为 `BLOCKED`；配置环境变量后执行 `python -m runtime.cli live-check --provider gemini` 即可直接解阻。
2. **移动端真机与模拟器运行**：本机缺少 Android 模拟器与连接真机，且 Windows 无法编译签名 iOS 应用；需在带模拟器/真机及 macOS/Xcode 环境中分别完成运行验收。
3. **A0 实体眼镜硬件与 BLE 真机链路**：待硬件冻结与 A0 样机就绪后，实现 `DeviceProtocolPort` 的原生 BLE GATT（`8f13a001-...`）与按需 Wi-Fi 媒体传输绑定。
