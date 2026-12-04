# ZYD HALO IC01｜`02_FW` 致 `03_SW` (SW-02) 协议 `v1.1.0` 增量联调同步指南

- **发送窗口**：`02_FW`（分支 `agent/fw-02`，PR #12）
- **接收窗口**：`03_SW`（分支 `agent/sw-02`，PR #10，当前审计基线 `25aa20bb151f396937a6b3b458f42ab0142330c1`）
- **机读同步契约**：`interfaces/device_protocol/FW02_TO_SW02_SYNC_GUIDE.json`
- **治理状态**：**`NOT FROZEN / NOT FOR FAB`**；`usbc_physical_transport_verified = false`

---

## 1. 权威协议文件与 SHA-256（供更新 `software/app/PROTOCOL_DEPENDENCY.json`）

| 仓库路径（分支 `agent/fw-02`） | 字节数 | SHA-256 |
|---|---:|---|
| `interfaces/device_protocol/DEVICE_PROTOCOL.json` | `51,041` | `0109b982ce8a08d8314d6d83be5a510501228503e9c534f70b6c4c56223cf83b` |
| `interfaces/device_protocol/test_vectors/protocol_vectors.json` | `41,193` | `634fe506ddfc95dd8f30445049015f3106e977459f38b102333fb18f10b1f52e` |
| `interfaces/device_protocol/simulator/mock_glasses_device.py` | `84,290` | `bd8e8306bdb162e20321d0c40b120fbbff08968e555c3fc455f55fb41f03e486` |
| `interfaces/device_protocol/simulator/mock_client.py` | `7,811` | `189949a02fecb4c220fa7d806d1d7e941fc6337592efa08f622a3683f9f72153` |

---

## 2. `02_FW` 已执行的跨窗口实况联调结论（`firmware/tests/run_sw02_e2e_compat.py`）

`02_FW` 以**只读方式**从 `25aa20bb` 提取 `SW-02` 未修改的真实 `Fw01ProtocolPort` 与 `Fw01WireClient`，直连 `FW-02 v1.1.0` 实况模拟器完成两组实测：
1. **向后兼容回归（`PASS`）**：未修改的 `SW-02`（`v1.0.0` 清单）与 `FW-02 v1.1.0` 模拟器零故障跑通 `discovery -> hello(1.0.0) -> HMAC -> device.status.get -> heartbeat -> button/voice -> ai.result.deliver -> degraded cell refresh -> disconnect -> reconnect_with_backoff`。
2. **`v1.1.0` 增量预联调（`PASS`）**：`SW-02` 现有 `Fw01WireClient` 仅将 `protocol_version` 切换为 `"1.1.0"` 即可原生协商 `1.1.0` 并通过 HMAC 鉴权、DFU `1605` 乱序拦截与 SHA-256 提交、音频帧 `1511/1509/1510` 与结构化故障码 `2011/2012/2013` 校验！

---

## 3. `03_SW` 升级至 `v1.1.0` 的最小增量改动清单（严禁自造字段）

1. **更新依赖锁**：将 `software/app/PROTOCOL_DEPENDENCY.json` 指向 `agent/fw-02` 最新 commit、`protocol_version: "1.1.0"` 及上表 4 份 SHA-256。
2. **扩充错误码字典（`PROTOCOL_ERROR_CATALOG`）**：保留原有 `0` 及 `1001..1604`（含 `1406 ERR_HW_UNFROZEN`），增量加入 8 项：`1509 ERR_AUDIO_SEQ_GAP`、`1510 ERR_AUDIO_FLOW_CONTROL_PAUSE`、`1511 ERR_AUDIO_LENGTH_MISMATCH`、`1605 ERR_DFU_SEQ_OUT_OF_ORDER`、`1606 ERR_DFU_TRANSPORT_UNVERIFIED`、`1607 ERR_DFU_SIGNATURE_REQUIRED`、`1608 ERR_DFU_ROLLBACK_TRIGGERED`、`1609 ERR_DFU_ABORTED`。
3. **接入四电池诚实可观测性字段**：在 `parse_device_telemetry` 中读取 `battery_system.telemetry_capability`、`unknown_channel_mask`、`soc_source`、单芯 `measurement_state` / `hw_prot_observable` / `charger_state` / `fault_codes`、顶层 `active_fault_codes`（`2001..2016`）与 `thermal.sensor_validity_mask`；当 `measurement_state == "unavailable"` 或 `soc_source == "unknown"` 时明确标为不可测。
4. **接入音频帧流控与 DFU 状态查询**：支持 `voice.audio.chunk` 的 `frame_seq`/`byte_length` 校验与 `1510` 退避，并接入 `dfu.capabilities.get` / `dfu.status.get` / `ota.chunk`（UI 显式提示 `usbc_physical_transport_verified = false`）。
5. **复跑 18 组共享向量**：`TV-01..TV-12`（`v1.0.0` 回归）+ `TV-13..TV-18`（`v1.1.0` 新增）。
