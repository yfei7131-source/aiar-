# ZYD HALO 统一设备通信协议（`interfaces/device_protocol/`）

- **唯一维护目录**：`interfaces/device_protocol/`
- **唯一维护者**：`02_FW`（FW-02，继承自 FW-01）
- **当前候选版本**：`1.1.0`（`r3-fw02-candidate`，严格向后兼容 `1.0.0`）
- **状态标签**：**`NOT FROZEN / NOT FOR FAB`**
- **管理基线锚点**：`aiar-` `main` @ `f5246ac7ec02c99c6141a1f518358347410feaa0`（继承 FW-01 @ `d1ba1449fa435f36ee101dd908352f36471622d5`）
- **协同规则**：`03_SW`（SW-01 @ `d53a5c2cc24e29cb75b2716b903b74355d57b23a` 及后续 SW-02）与其他消费方直接复用本协议、共享测试向量与模拟眼镜设备；所有 `v1.0.0` 回归向量（`TV-01`–`TV-12`）保持 100% 兼容通过，新增 `v1.1.0` 增量能力（`TV-13`–`TV-18`）均为纯增量扩展，**禁止另建不兼容协议**。

---

## 1. 目录结构

| 文件/目录 | 用途 |
|---|---|
| `DEVICE_PROTOCOL.json` | 权威版本化协议定义（`v1.1.0`，25 个操作、47 个错误码、16 个结构化故障码 `2001–2016`、音频帧与信用窗口流控规范、DFU 能力协商与状态机、USB-C 诚实未验证标记） |
| `test_vectors/protocol_vectors.json` | 18 组共享协议自动化测试向量（保留全部 12 组 `v1.0.0` 向量 `TV-01..TV-12` + 新增 6 组 `v1.1.0` 向量 `TV-13..TV-18`；由 Python 模拟器与编译后的 C11 固件核心双端 1:1 校验） |
| `simulator/mock_glasses_device.py` | 零外部依赖（Python 3.10+ 标准库）可运行模拟眼镜设备（BLE 控制通道 NDJSON/TCP + Wi-Fi 媒体通道 HTTP/1.1 + DFU 分片校验 + 测试故障/可观测性注入接口） |
| `simulator/mock_client.py` | 轻量客户端辅助库（HMAC-SHA256 鉴权、Range 分块拉取、SHA-256 校验、DFU 能力查询与断连重连），可供 `03_SW` 直接复用或对照 |
| `tests/run_protocol_tests.py` | 端到端协议自动化测试套件（Schema 完整性校验 + 全部 18 组共享向量 + Wi-Fi Range/ETag/DELETE/断连撤权 + DFU 真实 SHA-256 校验） |

---

## 2. `v1.0.0 -> v1.1.0` 增量变更与向后兼容策略

| 维度 | `v1.1.0` 增量能力 | 对 `v1.0.0` / `SW-01` 兼容性 |
|---|---|---|
| **版本协商（`hello`）** | 发送 `protocol_version="1.1.0"` 且 `max_protocol_version >= "1.1.0"` 时协商 `"1.1.0"`；发送 `"1.0.0"` 信封的旧客户端保持协商 `"1.0.0"`；`auth.verify` 按请求信封版本校验 HMAC | **100% 向后兼容**（`SW-01` `Fw01ProtocolPort` 无需改码直接联调通过） |
| **四电池可观测性与结构化故障码** | `device.status.get` 增量补充 `active_fault_codes`（`2001–2016`）、`battery_system.telemetry_capability`（`full_measured / degraded_partial / unmeasured_estimated`）、`unknown_channel_mask`、`soc_source`（`measured / estimated / unknown`），单芯增加 `measurement_state`、`valid_mask`、`hw_prot_observable`、`charger_state`、`fault_codes` | 纯增量字段；绝不将未测或估算值伪装为实测值 |
| **音频传输帧与流控** | `voice.request.start` 返回 `flow_control`（`credit_window`、`credits_granted`、`backpressure`）；`voice.audio.chunk` 校验序列号（`1509`）、解码长度一致性（`1511`）、帧时间戳与错误码、信用窗口反压暂停（`1510`）；明确 ESP32-S3 上行带宽与缓冲边界 | 兼容 `v1.0.0` 首帧 1-based `chunk_seq` 与无 `byte_length` 旧载荷 |
| **DFU 能力协商与安全双槽状态机** | 新增 `dfu.capabilities.get`、`dfu.status.get`、`ota.chunk`（严格顺序 `1605` + 真实增量 SHA-256）；`ota.prepare/commit/rollback_confirm` 输出标准 `dfu_state`（含 `FAILED_RECOVERED` 回滚保持） | 明确声明 `usbc_physical_transport_verified = false`，绝不宣称 USB-C 物理传输已完成实机验证 |

---

## 3. 通道严格分工（BLE 控制 vs Wi-Fi 媒体 vs USB-C 维护）

| 通道 | 协议标识 | 物理/模拟传输 | 允许负载 | 明确禁止负载 / 实机约束 |
|---|---|---|---|---|
| **BLE 控制通道** | `ble_control` | 实机 BLE 5.0 2M GATT (`8f13a001-...`, `a010`–`a013` 兼容 `a002`–`a005`) / 模拟器 TCP NDJSON (`127.0.0.1:18761`) | 发现、协商、HMAC 鉴权、心跳、设备/四电池/温控状态、短指令低码率 Opus（≤16 kbps, 20 ms 帧 40 B, 单片 ≤512 B）、AI 文本/TTS 提示、Wi-Fi 会话协商、DFU 控制信令 | **严禁**原始 16 kHz PCM 音频流（256 kbps）、JPEG 拍照图像、MJPEG/H.264 视频流、大体积 OTA 固件（越界返回 `1501 ERR_CHANNEL_BANDWIDTH_EXCEEDED`） |
| **Wi-Fi 媒体数据通道** | `wifi_media` | 实机按需 2.4 GHz Wi-Fi 4 临时 SoftAP + 本地 HTTP/1.1 / 模拟器 HTTP (`127.0.0.1:18762`) | Bearer 64-hex 鉴权下的 JPEG 分块拉取（单闭区间 `Range` ≤ 16384 B + `ETag` SHA-256 + `DELETE` 清零）、持续 PCM/Opus 音频流（单帧 ≤ 4096 B 音频载荷 / ≤ 16384 B 传输块）、受温控约束预览流、OTA 分片 | 禁止无物理配对窗口开启、禁止浏览器 Origin、禁止跨会话/断连后复用 Token、禁止凭据落盘或打印日志 |
| **USB-C 维护通道** | `usbc_maintenance` | 实机 PCB3 统一 USB-C（`TUSB320L` + USB 2.0 CDC，**尚未在实机验证：`physical_transport_verified = false`**）/ 模拟器 `channel="usbc_maintenance"` | 工厂诊断、崩溃摘要、离线 DFU/OTA 恢复、高权限状态查询 | 不替代硬件电池保护；R2 实测 `J_TAIL_3` 尚未拉通 `TUSB320L` I2C，实机物理传输处于 `BLOCKED` |

---

## 4. `03_SW` 快速启动与回归验证

```bash
# 1. 启动本地模拟眼镜（零第三方依赖，仅需 Python 3.10+）
python interfaces/device_protocol/simulator/mock_glasses_device.py --ble-port 18761 --wifi-port 18762

# 2. 运行全量 18 组协议测试向量与端到端联调测试
python interfaces/device_protocol/tests/run_protocol_tests.py
```

默认参数与诚实门禁说明：
- 默认开发测试共享密钥（仅模拟器）：`zyd-halo-a0-sim-dev-secret-do-not-use-in-prod`
- **诚实隐私门禁默认值**：模拟器启动后 `privacy_hw_interlock_verified` 默认为 `false`，直接拍照返回 `1302 ERR_PRIVACY_UNVERIFIED`。仅当测试夹具显式调用 `POST /v1/sim/fault {"privacy_hw_verified_mock_fixture": true}` 后，返回帧标记 `"source": "simulator_fixture"`。
- **诚实电池/USB-C 可观测性**：支持通过 `POST /v1/sim/cell_observability`、`POST /v1/sim/i2c_fault`、`POST /v1/sim/audio_backpressure` 注入不可测槽位、双 `BQ27427` `0x55` 冲突、`BMI270` 电平故障与音频缓冲反压；DFU 始终输出 `usbc_physical_transport_verified: false`。
