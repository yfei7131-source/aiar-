# ZYD HALO EDA-03 — 外部目标清单、Ed25519 签名授权与抗重放规范 (`v3.2.0`)

**适用版本**：`HALO EDA Executor v3.2.0`（`halo_trust_core.py` + `halo_patch_engine_v3.py` + `halo_unified_mutations.py`）  
**关闭缺陷**：`V311-TRUST-01`（独立密码学信任根与抗重放）、`V311-CLI-02`（全修改入口统一纳管）及历史 `P0-01`/`P0-02`/`V3-DEF-01A/03/04`  
**零回退原则**：`v3.2.0` 彻底废止 `v3.1.1` 纯 JSON 无签名授权格式，缺失有效 Ed25519 签名或可信根未部署时**无条件 fail-closed**。

---

## 1. Ed25519 域分离签名封包规范（Signature Envelope）

所有受信任的外部输入（`--target-manifest`、`--auth-manifest`、`--trusted-baseline`）均须携带如下 `signature` 块：

```json
{
  "signature": {
    "algorithm": "Ed25519",
    "domain": "<DOMAIN_TAG>",
    "key_id": "<KEY_ID_FROM_PINNED_TRUST_ROOT>",
    "signer_role": "00_MASTER",
    "signed_utc": "2026-12-05T10:00:00Z",
    "payload_sha256": "<SHA256_OF_CANONICAL_PAYLOAD_WITHOUT_SIGNATURE>",
    "signature_b64": "<BASE64_64BYTE_ED25519_SIGNATURE>"
  }
}
```

- **规范化载荷（Canonical Payload）**：剥离顶层 `signature` 键后，按 `json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")` 序列化。
- **签名原文**：`f"{domain}\n".encode("utf-8") + canonical_payload_bytes`。
- **三大独立域标签（防止跨文件签名重放）**：
  1. `ZYD-HALO-V320-TARGET-MANIFEST-V1`（用于 `--target-manifest`）
  2. `ZYD-HALO-V320-AUTH-GRANT-V1`（用于 `--auth-manifest`）
  3. `ZYD-HALO-V320-TRUSTED-BASELINE-V1`（用于 `--trusted-baseline`）

---

## 2. 信任根规范 (`halo_trust_root_v2`)

| 模式 | 路径与来源 | `root_purpose` 必填值 | 公钥约束 | 适用范围 |
| :--- | :--- | :--- | :--- | :--- |
| **`PRODUCTION`（默认）** | 硬编码 `/etc/zyd-halo/trust_root/master_trust_root.json`（`root:root`、`0444`、非符号链接、执行者不可写；**禁止 CLI/环境变量/仓内配置覆盖**） | `"PRODUCTION_MASTER_TRUST_ROOT"` 且 `deployment_status == "DEPLOYED"` | `production_allowed == true`，禁止 `TEST*` 前缀；支持 `revoked_key_ids` 与 `not_before_utc`/`not_after_utc` | 正式工程执行；未部署时返回 **`EXIT_BLOCKED (3)`** `PRODUCTION_TRUST_ROOT_UNDEPLOYED` |
| **`ISOLATED_TEST`（显式隔离）** | 须同时传 `--isolated-test-mode` + `--isolated-test-trust-root <path>` | `"ISOLATED_TEST_ONLY_NOT_PRODUCTION"` | 仅允许 `TEST-ISOLATED-*` 且 `production_allowed == false` | **严禁触碰任何正式仓库目录**；报告永久标注 `production_trust_root_verified = false` |

---

## 3. 统一授权清单 (`halo_master_authorization_v2`) 与可信基线 (`halo_master_trusted_baseline_v2`)

### 3.1 `halo_master_authorization_v2` 必填绑定字段

- **身份与防重放**：`schema == "halo_master_authorization_v2"`、`schema_version == "2.0.0"`、`project_id == "ZYD_HALO"`、`approval_id`（匹配 `^MASTER-[A-Z0-9][A-Z0-9_-]{3,63}$` 且禁含 `FORGED`/`SELF`/`SPOOF`/`PENDING` 等禁用词）、`nonce`（16–128 位唯一随机令牌，执行提交后原子写入 `ReplayLedger`）。
- **时效窗**：`issued_utc <= now_utc < expires_utc`（须含 UTC 时区后缀）。
- **目标绑定 (`target_binding`)**：强制绑定 `pcb_sha256`、`sch_sha256`、`pro_sha256`、`dru_sha256`、`netlist_sha256`、`fp_lib_table_sha256`、`footprints_tree_sha256`、`target_manifest_sha256`，并支持可选 `target_git_commit`。
- **操作范围 (`allowed_operations`)**：子集选自 `apply_patch`、`ripup_track`、`ripup_via`、`ripup_arc`、`place_footprint`、`edit_schematic`、`route_region`。
  - 涉及拆线：额外强制 `allowed_nets`、`authorized_objects`（精确绑定实板 KiCad UUID `object_id` + 几何）及 `max_removed_*`。
  - 涉及 `place_footprint`：额外强制 `place_scope`（`allowed_refs`、`max_delta_mm`、`allow_rotation`）。
  - 涉及 `edit_schematic`：额外强制 `schematic_scope`（`allowed_label_renames`、`allow_parity_delta`）。

### 3.2 `halo_master_trusted_baseline_v2` 必填绑定字段

- 须由可信 `00_MASTER` / `CENTRAL_SECURITY_ADMIN` 私钥按域 `ZYD-HALO-V320-TRUSTED-BASELINE-V1` 签名；
- `approved_authorizations` 条目精确锚定 `approval_id`、`nonce`、`snapshot_version`、`target_pcb_sha256`、`target_manifest_sha256`、`auth_manifest_sha256`。

---

## 4. `v3.2.0` 新增与核心拒绝码表

| 拒绝码 (`failure_code`) | 退出码 | 触发场景 |
| :--- | :---: | :--- |
| `PRODUCTION_TRUST_ROOT_UNDEPLOYED` | `3` | 默认正式模式未部署 `/etc/zyd-halo/trust_root/master_trust_root.json` |
| `PRODUCTION_TRUST_ROOT_NOT_ADMIN_OWNED` / `WRITABLE_BY_EXECUTOR` | `3` | 正式信任根属主非 `root` 或对执行者可写 |
| `TRUST_ROOT_ENV_OVERRIDE_PROHIBITED` | `1` | 检测到 `HALO_TRUST_ROOT`/`HALO_SKIP_SIGNATURE` 等禁止环境变量 |
| `TEST_TRUST_ROOT_FORBIDDEN_IN_PRODUCTION` | `1` | 未启用 `--isolated-test-mode` 却传入测试信任根 |
| `ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET` | `1` | 隔离测试模式尝试指向正式仓库目录 |
| `*_UNSIGNED_REJECTED` | `1` | 传入无签名 `freeze-manifest` 草稿或旧版 `v3.1.1` 纯 JSON 文件（阻断 `TB-01`/`TB-02`） |
| `*_UNKNOWN_SIGNING_KEY_ID` / `*_REVOKED_SIGNING_KEY_ID` | `1` | 未知攻击者公钥或已吊销密钥 |
| `*_SIGNATURE_INVALID` / `*_PAYLOAD_SHA256_MISMATCH` / `*_SIGNATURE_DOMAIN_MISMATCH` | `1` | 签名位翻转、载荷篡改或跨域名重放 |
| `AUTH_REPLAY_DETECTED` | `1` | 已消费 `(approval_id, nonce)` 或 `auth_manifest_sha256` 二次重放 |
| `AUTH_MANIFEST_EXPIRED` / `AUTH_MANIFEST_NOT_YET_VALID` | `1` | 授权过期或未生效 |
| `AUTH_PLACE_REF_OUT_OF_SCOPE` / `AUTH_SCH_RENAME_OUT_OF_SCOPE` | `1` | `place` 或 `edit-sch` 超出授权对象范围 |
| `LEGACY_MUTATION_ENTRYPOINT_DISABLED` / `DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED` | `1` | 调用已禁用旧路由/基准或无令牌直接调用 `router_6l_hdi` |
| `MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK` | `1` | 多文件提交中断并完成落盘 SHA-256 精确回滚 |

示例模板见 `templates/TRUST_ROOT_EXAMPLE_SCHEMA.json`、`templates/MASTER_AUTH_GRANT_V2_EXAMPLE.json`、`templates/MASTER_TRUSTED_BASELINE_V2_EXAMPLE.json` 与 `templates/TARGET_MANIFEST_EXAMPLE.json`。
