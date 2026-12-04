# ZYD HALO 统一设备通信协议（`interfaces/device_protocol/`）

- **唯一维护目录**：`interfaces/device_protocol/`
- **唯一维护者**：Agent 2（FW-01）
- **当前候选版本**：`1.0.0`（`a0-candidate`）
- **基线提交**：`aiar-` `main` @ `1474a0d8cefc4644b0863ddca523eb2dde71a8f3`
- **协同规则**：Agent 3（SW-01）及其他消费方按 `agent/fw-01` 对应 commit 直接复用本协议、共享测试向量与模拟眼镜设备；如需修改字段、错误码或行为，请通过自动化测试结果向 Agent 2 提单协商，**禁止另建不兼容协议**。

---

## 1. 目录结构

| 文件/目录 | 用途 |
|---|---|
| `DEVICE_PROTOCOL.json` | 权威版本化协议定义（发现、连接、HMAC 鉴权、四电池/温控状态、语音/媒体/AI 消息结构、错误码、超时/重连、兼容升级） |
| `test_vectors/protocol_vectors.json` | 共享协议自动化测试向量（含明确前置条件、线缆输入与精确预期输出；由 Python 模拟器与 C11 固件核心双端共同校验） |
| `simulator/mock_glasses_device.py` | 零外部依赖（Python 3.10+ 标准库）可运行模拟眼镜设备（同时暴露 BLE 控制通道 NDJSON/TCP + Wi-Fi 媒体通道 HTTP/1.1 + 测试故障注入接口） |
| `simulator/mock_client.py` | 轻量客户端辅助库（含 HMAC-SHA256 鉴权、分块 Range 拉取、SHA-256 校验、断连/重连示例），可供 Agent 3 直接复用或对照实现 |
| `tests/run_protocol_tests.py` | 端到端协议自动化测试套件（Schema 完整性校验 + 全量共享测试向量 + Wi-Fi Range/ETag/DELETE/断连撤权 + 异常/重连验证） |

---

## 2. 通道严格分工（BLE 控制 vs Wi-Fi 媒体 vs USB-C 维护）

| 通道 | 协议标识 | 物理/模拟传输 | 允许负载 | 明确禁止负载 |
|---|---|---|---|---|
| **BLE 控制通道** | `ble_control` | 实机 BLE 5.0 2M GATT (`8f13a001-...`, `a010`–`a013` 兼容 `a002`–`a005`) / 模拟器 TCP NDJSON (`127.0.0.1:18761`) | 发现、协商、HMAC 鉴权、心跳、设备/四电池/温控状态、短指令低码率 Opus（≤16 kbps, 单片 ≤512B）、AI 文本/TTS 提示、Wi-Fi 会话协商 | **严禁**原始 16kHz PCM 音频流、JPEG 拍照图像、MJPEG/H.264 视频流、大体积 OTA 固件（越界返回 `1501 ERR_CHANNEL_BANDWIDTH_EXCEEDED`） |
| **Wi-Fi 媒体数据通道** | `wifi_media` | 实机按需 2.4 GHz Wi-Fi 4 临时 SoftAP + 本地 HTTP/1.1 / 模拟器 HTTP (`127.0.0.1:18762`) | Bearer 64-hex 鉴权下的 JPEG 分块拉取（单闭区间 `Range` ≤ 16384B + `ETag` SHA-256 + `DELETE` 清零）、持续 PCM/Opus 音频流、受温控约束的预览流、OTA 分片 | 禁止无物理配对窗口开启、禁止浏览器 Origin、禁止跨会话/断连后复用 Token、禁止凭据落盘或打印日志 |
| **USB-C 维护通道** | `usbc_maintenance` | 实机 PCB3 统一 USB-C (`TUSB320L` + USB 2.0 CDC) / 模拟器 `channel="usbc_maintenance"` | 工厂诊断、崩溃摘要、离线 DFU/OTA 恢复、高权限状态查询 | 不替代硬件电池保护 |

---

## 3. Agent 3（SW-01）快速启动模拟眼镜设备

```bash
# 1. 启动本地模拟眼镜（零第三方依赖，仅需 Python 3.10+）
python interfaces/device_protocol/simulator/mock_glasses_device.py --ble-port 18761 --wifi-port 18762

# 2. 运行全量协议测试向量与端到端联调测试
python interfaces/device_protocol/tests/run_protocol_tests.py
```

默认参数说明：
- 默认开发测试共享密钥（仅模拟器）：`zyd-halo-a0-sim-dev-secret-do-not-use-in-prod`
- **诚实隐私门禁默认值**：模拟器启动后 `privacy_hw_interlock_verified` 默认为 `false`，直接拍照会返回 `1302 ERR_PRIVACY_UNVERIFIED`（绝不伪造真机已通过物理隐私互锁）。仅当联调脚本显式调用 `POST /v1/sim/fault {"privacy_hw_verified_mock_fixture": true}` 启用仿真测试夹具后，返回帧会明确标记 `"source": "simulator_fixture"`。
- Wi-Fi 媒体会话开启前必须通过 `POST /v1/sim/button {"action": "hold_3s_pairing_window"}` 模拟 3 秒物理长按打开 30 秒配对窗口；远端协议命令不可绕过物理配对窗口。
