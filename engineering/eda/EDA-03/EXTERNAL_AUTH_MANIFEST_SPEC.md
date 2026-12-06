# ZYD HALO EDA-03 — 外部目标清单、Ed25519 签名授权、双准入凭证与抗重放规范 (Candidate `v3.2.3`)

- **适用版本**：`HALO EDA Executor v3.2.3`（候选版本，非生产准入发布；任务 `IC01-R1-G-06`）
- **闭环范围**：定向关闭 `GAP-V322-M04-01`、`GAP-V322-M04-02`、`GAP-V322-M04-03` 及 `OBS-04` 模板漂移，完整保留 `v3.2.2` 既有验签、路径保护、锁铜、8 门禁及多文件 WAL 原子回滚。

---

## 1. 五大独立 Ed25519 域分离标签（Domain Separation）

| 域标签 (`signature.domain`) | 对应文件 | 允许签名角色 | 用途 |
| :--- | :--- | :---: | :--- |
| `ZYD-HALO-V320-TARGET-MANIFEST-V1` | `--target-manifest` (`halo_target_manifest_v2` `2.0.0`) | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` | 绑定目标工程 10+ 项哈希、`target_class` 与规范化路径哈希 |
| `ZYD-HALO-V320-AUTH-GRANT-V1` | `--auth-manifest` (`halo_master_authorization_v2` `2.1.0`) | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` | 绑定 `target_class`、`approval_namespace`、目标/输出路径哈希、操作范围与单次 `nonce` |
| `ZYD-HALO-V320-TRUSTED-BASELINE-V1` | `--trusted-baseline` (`halo_master_trusted_baseline_v2` `2.1.0`) | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` | 锚定授权与目标清单哈希、`target_class` 与 `approval_namespace` |
| `ZYD-HALO-V323-QA-PLATFORM-ADMISSION-V1` | `--platform-admission` (`halo_qa_platform_capability_admission_v1` `1.0.0`) | `01_QA`（生产信任链待中央批准前 `BLOCKED`） | Stage 4 平台能力准入（强制 `formal_routing_authorized == false`，绝不可单独授权正式布线） |
| `ZYD-HALO-V323-QA-FORMAL-CLEARANCE-V1` | `--formal-target-clearance` (`halo_qa_formal_target_clearance_v1` `1.0.0`) | `01_QA`（生产信任链待中央批准前 `BLOCKED`） | Stage 6 正式目标放行（强制绑定引擎版本、Stage 4 凭证哈希、规范化目标路径哈希、全量正式目标哈希及清理 UUID） |

---

## 2. 目标分类 (`target_class`)、路径互斥与命名空间绑定

| `target_class` | 强制 `approval_namespace` | 允许 `approval_id` 正则 | 允许文件系统域（严格互斥，不靠文件名或前缀） | Stage 4/6 QA 凭证要求 |
| :--- | :---: | :--- | :--- | :--- |
| `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` | `TEST-CAP` | `^(?:MASTER-)?TEST-CAP-[A-Z0-9][A-Z0-9_-]{2,63}$` | 仅限 `NON_FORMAL_TEST_DOMAIN`（脱离全部正式保护目录、Git 仓库/工作树、`/srv/zyd-halo/ro` 及 `/etc/zyd-halo`） | **不要求**（消除 Stage 3/4 循环依赖；禁止附带 `QA_FORMAL_TARGET_CLEARANCE`） |
| `FORMAL_SNAP1` | `SNAP1-FORMAL` | `^(?:MASTER-)?SNAP1-FORMAL-[A-Z0-9][A-Z0-9_-]{2,63}$` | 仅限 `PRODUCTION` 模式下的 `FORMAL_RELEASE_DOMAIN`（严禁 `--isolated-test-mode`、临时目录或测试工作区） | **强制同时要求**已验签的 `QA_PLATFORM_CAPABILITY_ADMISSION` + `QA_FORMAL_TARGET_CLEARANCE` |

- **旧 Schema Fail-Closed**：`halo_target_manifest_v1`、`halo_master_authorization_v2` `2.0.0`、`halo_master_trusted_baseline_v2` `2.0.0` 或缺失/未知 `target_class` 均无条件拒绝（`rc=1`），目标文件零字节修改。
- **连续防重放 (`halo_replay_ledger_v3`)**：兼容读取历史 `v1`/`v2`/`v3` 账本且永不清空；全局拦截跨类别/跨命名空间的 `nonce`、`approval_id` 或 `auth_manifest_sha256` 复用，并记录 `target_class`、`approval_namespace`、`admission_stage` 及全部凭证哈希。
- **生产签名权边界**：既有生产信任根 `halo_trust_root_v2` 仅授权 `00_MASTER` / `CENTRAL_SECURITY_ADMIN`。`v3.2.3` 不自行创造 `01_QA` 生产签名权；在中央与负责人批准独立 `qa_trust_root.json` 或 `halo_trust_root_v3` 前，生产 `FORMAL_SNAP1` 保持 fail-closed 返回 **`rc=3`** (`PRODUCTION_QA_TRUST_CHAIN_UNAPPROVED_BLOCKED`)。

---

## 3. 示例模板与验证器严格对齐 (`OBS-04`)

`templates/` 下全部 6 份模板均携带显式非生产声明与占位签名，严格通过真实结构验证器（`validate_target_manifest_strict`、`validate_auth_grant_schema_strict`、`validate_trusted_baseline_schema_strict`、`validate_qa_platform_admission_schema_strict`、`validate_qa_formal_clearance_schema_strict`），同时确保永远无法通过 Ed25519 密码学验签。
