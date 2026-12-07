# ZYD HALO EDA-03 — 双信任根、防重放账本、检查点连续性与持久化证明规范 (Candidate `v3.2.6`)

- **适用版本**：`HALO EDA Executor v3.2.6`（候选版本，非生产准入发布；任务 `IC01-R1-J-06`）
- **闭环范围**：定向闭环 `R1G-EDA-LEDGER-01`（防重放账本 fail-closed、独立外部检查点、受控引导/迁移、并发与崩溃恢复）与 `DEC-09`（独立 `/etc/zyd-halo/trust_root/qa_trust_root.json`、双根公钥实体零复用、真实执行器代码与依赖摘要绑定），完整保留 `v3.2.3` 既有目标分类、路径互斥、命名空间、锁铜、8 门禁与原子回滚。

---

## 1. 独立双信任根与七大 Ed25519 域分离标签 (`DEC-09`)

- **MASTER 生产信任根**：`/etc/zyd-halo/trust_root/master_trust_root.json`（`halo_trust_root_v2`，仅允许 `00_MASTER` / `CENTRAL_SECURITY_ADMIN`）
- **独立 QA 生产信任根**：`/etc/zyd-halo/trust_root/qa_trust_root.json`（`halo_qa_trust_root_v1` `1.0.0`，`root:root 0444`、`nlink=1`、非符号链接、原生 POSIX 文件系统，仅允许 `01_QA`）
- **跨根严格隔离**：禁止两根指向同一文件/inode、禁止任何 `key_id` 或 32 字节 Ed25519 公钥实体（`public_key_sha256`）跨根复用（`DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN`）、禁止 MASTER 代签 QA 凭证或 QA 代签 MASTER 授权。

| 域标签 (`signature.domain`) | 对应文件 / Schema | 校验信任根 | 允许签名角色 |
| :--- | :--- | :---: | :---: |
| `ZYD-HALO-V320-TARGET-MANIFEST-V1` | `--target-manifest` (`halo_target_manifest_v2` `2.0.0`/`3.2.6`) | `master_trust_root.json` | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` |
| `ZYD-HALO-V320-AUTH-GRANT-V1` | `--auth-manifest` (`halo_master_authorization_v2` `2.1.0`) | `master_trust_root.json` | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` |
| `ZYD-HALO-V320-TRUSTED-BASELINE-V1` | `--trusted-baseline` (`halo_master_trusted_baseline_v2` `2.1.0`) | `master_trust_root.json` | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` |
| `ZYD-HALO-V324-LEDGER-BOOTSTRAP-V1` | 账本生产首次引导授权 (`halo_ledger_bootstrap_authorization_v1`) | `master_trust_root.json` | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` |
| `ZYD-HALO-V324-LEDGER-MIGRATION-V1` | 旧账本受控迁移授权 (`halo_ledger_migration_authorization_v1`) | `master_trust_root.json` | `00_MASTER` / `CENTRAL_SECURITY_ADMIN` |
| `ZYD-HALO-V324-QA-PLATFORM-ADMISSION-V1` | `--platform-admission` (`halo_qa_platform_capability_admission_v1` `1.1.0`) | `qa_trust_root.json` | `01_QA` |
| `ZYD-HALO-V324-QA-FORMAL-CLEARANCE-V1` | `--formal-target-clearance` (`halo_qa_formal_target_clearance_v1` `1.1.0`) | `qa_trust_root.json` | `01_QA` |

---

## 2. QA 双准入凭证真实代码/依赖/双根/证据绑定与零循环依赖

- **Stage 4 平台能力准入 (`QA_PLATFORM_CAPABILITY_ADMISSION.json` `1.1.0`)**：强制 `formal_routing_authorized == false`，绑定实时计算的 `executor_code_bundle_sha256`（10 个受控运行时 Python 模块整包摘要）、`dependency_fingerprint_sha256`（引擎/Python/`cryptography`/`pcbnew` 版本摘要）、`pinned_master_trust_root_sha256`、`pinned_qa_trust_root_sha256` 及 `controlled_test_evidence`；绝不可替代 Stage 6 授权正式布线。
- **Stage 6 正式目标准入 (`QA_FORMAL_TARGET_CLEARANCE.json` `1.1.0`)**：强制 `formal_routing_authorized == true`，绑定上述全部实时代码/依赖/双根摘要、`platform_admission_sha256`、规范化目标路径哈希、全部正式目标工程哈希与清理 UUID 白名单。
- **零循环依赖**：`CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` 未携带 QA 凭证时，既不要求 `qa_trust_root.json` 也不要求 Stage 4 凭证；`FORMAL_SNAP1` 必须同时满足 MASTER 独立正式授权 + Stage 4 平台准入 + Stage 6 正式目标准入。

---

## 3. 防重放账本 Fail-Closed、外部独立检查点与崩溃恢复 (`R1G-EDA-LEDGER-01`)

- **活动 Schema**：`halo_replay_ledger_v4` (`4.0.0`)，包含 `ledger_id`、`environment`、`sequence_number`、链式 `prev_entry_sha256`/`entry_sha256`、`chain_tip_sha256`、`ledger_state_sha256`、`pending_commits` 与 `consumed`（跨类别/跨命名空间全局校验 `nonce`、`approval_id`、`auth_manifest_sha256` 唯一性）。
- **严格 Fail-Closed**：损坏 JSON、0 字节空文件、未知 Schema、字段/类型非法、重复身份、哈希链断裂、I/O 错误、生产缺失未初始化账本、未授权旧 Schema（`v1`/`v2`/`v3`）写入、与独立检查点回滚/截断/脱节均直接拒绝并保留原始文件零篡改，严禁退化为 `[]` 或未消费。
- **独立外部检查点**：生产候选路径 `/var/log/zyd-halo-audit/ledger_checkpoint.jsonl`（`halo_replay_checkpoint_v1`，`root` 只追加信任域，禁止与 `replay_ledger.json` 处于同一目录/可回滚域）。DEC-11 宿主未选，真实部署持久性仍为 `BLOCKED`。
- **并发与崩溃顺序**：Windows 缺少等价 POSIX 锁/持久化语义时生产模式直接 `BLOCKED`（`rc=3`）；POSIX 下通过 `fcntl.flock(LOCK_EX)` + 两阶段 WAL `pending_commits` 预留（目标写入前落盘 -> 提交成功后提升为 `consumed` / 经核验完整回滚后清除 / 崩溃后保守阻断并通过 `recover_replay_ledger_crash_state()` 确定性恢复）消除并发双写与提交后崩溃重放窗口。

## 11. Candidate v3.2.7 (`IC01-R1-L-06`) Durability-Proof Atomicity & Recovery Symmetry Addendum

- **Engine Version**: `3.2.7` (`CANDIDATE_ONLY_NOT_RELEASED_NOT_PRODUCTION_ADMITTED`), durability proof schema `halo_durability_proof_v1` `1.1.0` (backward-compatible reader for `1.0.0` & `1.1.0`).
- **R1K-EDA-PROOF-01 Closure**: Destructive in-place `os.ftruncate(fd, 0)` is completely removed. Stage-4 proof commit uses atomic temp write -> proof `os.fsync` -> durable `<target>.durability.committing` barrier (`O_CREAT|O_EXCL|O_NOFOLLOW` + `fsync` + `replace` + `os.fsync(dir_fd)`) -> atomic `os.replace(tmp_proof, proof_name)` -> mandatory `os.fsync(dir_fd)` -> barrier `os.unlink` + `os.fsync(dir_fd)`. Readers check `.durability.committing` BEFORE trusting `DURABLY_COMMITTED`, so un-dir-fsynced proof files fail closed (`PROOF_COMMIT_DIR_FSYNC_PENDING`, `rc=3`) even across fresh subprocess restarts.
- **R1K-EDA-PROOF-02 Closure**: Stage-2 `os.replace` failure re-verifies live target bytes (`old_sha`) and restores prior proof atomically without `ftruncate(0)`. If cleanup restore also fails, the exception is NEVER swallowed: intact `PENDING_REPLACE_AND_DIR_FSYNC` (carrying `prev_file_sha256`) stays on disk and `PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED` (`rc=3`, `proof_state_uncertain=True`) blocks reads until locked recovery confirms `PRIOR_STATE`.
- **R1K-EDA-PROOF-03 Closure**: `recover_external_checkpoint_durability()` enforces ledger `pending_commits == []` (`REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED`, `rc=3`) and confirmed ledger durability (`REPLAY_LEDGER_DURABILITY_UNPROVEN_BLOCKED`, `rc=3`) under `ledger.lock -> checkpoint.lock`. `recover_replay_ledger_crash_state()` supports mutual-pending ledger-first recovery without deadlock and accurately returns `checkpoint_seal_required` & `sync_status: "SYNC_PENDING"` whenever ledger sequence leads checkpoint; all 7 CLI entrypoints block consumption (`REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED`, `rc=3`) until sealed.
- **R1K-EDA-PROOF-04 Closure**: Windows isolated proof commit & recovery use temp + `os.fsync` (Win32 `FlushFileBuffers` with non-truncating `"r+b"` handle on recovery) + Win32 `MoveFileExW` `os.replace`, NEVER leaving `DURABLY_COMMITTED` on `fsync` failure. Proof explicitly records `platform_dir_fsync_supported: false` and `windows_replace_semantics: WIN32_MOVEFILEEX_REPLACE_EXISTING_NON_POSIX_NO_DIR_FSYNC`. Windows production stays unconditionally `BLOCKED (rc=3)`.
