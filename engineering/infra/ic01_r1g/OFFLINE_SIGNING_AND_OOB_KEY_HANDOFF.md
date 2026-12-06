# ZYD HALO｜IC01-R1-G-INFRA 离线签名、公钥带外核验、轮换与回滚规范 (`OFFLINE_SIGNING_AND_OOB_KEY_HANDOFF.md`)

> **安全红线声明**：本规范用于指导后续获批后的 Stage 2/3/6 实施。`INDEPENDENT_INFRA`、在线 `06_EDA` 及一切在线 Agent **严禁生成、接收、读取、缓存或写入任何 Ed25519 生产签名私钥**。本轮 `IC01-R1-G` **未生成私钥、未安装公钥**，`/etc/zyd-halo/trust_root/master_trust_root.json` 保持未部署（`BLOCKED`）。

---

## 1. 离线私钥托管边界（负责人 / `00_MASTER` 唯一控制）

1. **离线环境要求（满足任一即可，按安全强度排序）**：
   - **Tier K1（推荐）**：硬件安全模块 / 支持 Ed25519 的硬件令牌（如 YubiKey 5 / Nitrokey / HSM）配合离线操作端，私钥不可导出；
   - **Tier K2（最小成本可落地）**：气隙无网络 Linux Live USB（例如拔网线/禁 Wi-Fi 的 Ubuntu Live 介质）或独立离线物理机，私钥保存在口令加密离线介质（LUKS 加密 U 盘 + 物理备份封存），签发完毕即断电清除内存。
   - 当前负责人是否已具备离线/HSM 硬件：**`UNKNOWN_PENDING_OWNER_CONFIRMATION`**。
2. **绝对禁止事项**：
   - 禁止在当前 Windows 11 工作站、WSL2、生产执行宿主（VPS/VM/Linux）、Git 仓库、交付 ZIP、聊天记录或日志中生成或存储生产私钥、助记词、种子或口令。
   - 禁止使用任何 `TEST-ISOLATED-*` 密钥或 `production_allowed: false` 密钥冒充生产可信根（执行器 `halo_trust_core.py` 亦在代码层硬拒绝）。

---

## 2. 生产公钥生成、带外核验与中央锁登记流程（五步串联，缺一不可）

```mermaid
flowchart LR
  S1["1. Owner/00_MASTER 离线生成 Ed25519 密钥对\n导出仅含公钥的 master_trust_root.json\n及 32B 原始公钥 SHA-256"] --> S2["2. 双通道交付:\n通道A: 公钥 JSON 文件\n通道B(带外人审): 完整64位指纹 + 校验分组"]
  S2 --> S3["3. 01_QA 独立重算\n原始32B公钥 SHA-256 与 JSON 文件 SHA-256\n核对通道A==通道B并签发带外核验记录"]
  S3 --> S4["4. 中央治理在 main 登记公开指纹锁\n更新 public_key_fingerprint_lock = VERIFIED_LOCKED"]
  S4 --> S5["5. INDEPENDENT_INFRA 在独立宿主\n原子安装 root:root 0444 单链接 ext4 文件\n并核查6项属性回传 01_QA"]
```

### Step 1：离线导出仅含公钥的 `master_trust_root.json`（仅负责人离线执行）
- 符合 `halo_trust_root_v2` 规范：
  - `schema`: `"halo_trust_root_v2"`
  - `schema_version`: `"2.0.0"`
  - `root_purpose`: `"PRODUCTION_MASTER_TRUST_ROOT"`
  - `deployment_status`: `"DEPLOYED"`
  - `pinned_git_commit`: 待登记中央指纹锁的目标基线 Commit
  - `revoked_key_ids`: `[]`
  - `keys[0]`:
    - `key_id`: 非 `TEST*` 前缀（例如 `"MASTER-PROD-ED25519-2026Q4-01"`）
    - `signer_role`: `"00_MASTER"`
    - `algorithm`: `"Ed25519"`
    - `production_allowed`: `true`
    - `public_key_b64`: 32 字节原始 Ed25519 公钥的 Base64 编码
    - `not_before_utc` / `not_after_utc`: 明确有效时间窗（例如 1 年）
- 离线端同时计算并抄录两个 SHA-256 指纹：
  1. **`raw_public_key_sha256`** = `SHA-256(base64_decode(public_key_b64))`（32 字节原始公钥摘要，与 `halo_trust_core.py:921` 计算方式 100% 一致）；
  2. **`trust_root_file_sha256`** = `SHA-256(master_trust_root.json 完整 UTF-8 LF 字节)`。

### Step 2 & Step 3：`01_QA` 带外公钥指纹独立核验
- **通道 A（数据通道）**：提交仅含公钥的 `master_trust_root.json` 候选文件。
- **通道 B（独立带外通道）**：负责人通过独立人工渠道直接向 `01_QA` 与中央提供 `key_id`、`raw_public_key_sha256`、`trust_root_file_sha256` 及 `not_before_utc`/`not_after_utc`。
- **`01_QA` 独立核验动作**：
  1. 静态检查候选文件不含任何 `PRIVATE KEY`、`seed`、私钥字段，且 `production_allowed == true`、`key_id` 非 `TEST*`；
  2. 独立解码 `public_key_b64` 确认长度精确为 `32 bytes`，重算 `raw_public_key_sha256` 与 `trust_root_file_sha256`，确认与通道 B 逐字符一致；
  3. 出具独立核验记录后交中央登记。

### Step 4：中央 `main` 公开指纹锁登记
- 中央在 `main` 分支锁定 `key_id`、`raw_public_key_sha256`、`trust_root_file_sha256` 及 `01_QA` 核验 Commit，并将 `ADMISSION_STATE.json` 中 `public_key_fingerprint_lock` 更新为已锁状态。

### Step 5：`INDEPENDENT_INFRA` 原子安装与 6 项强制核查（仅获批部署窗口执行）
在独立生产 Linux 宿主上由 `infra_admin` 执行：
```bash
# 1. 核对来源文件 SHA-256 与中央 main 指纹锁完全一致（不一致立即中止）
sha256sum /tmp/intake/master_trust_root.json

# 2. 原子安装至硬编码原生 POSIX ext4 路径（root:root, 0444）
sudo install -d -m 0755 -o root -g root /etc/zyd-halo /etc/zyd-halo/trust_root
sudo install -m 0444 -o root -g root /tmp/intake/master_trust_root.json \
  /etc/zyd-halo/trust_root/master_trust_root.json
# 可选防误改加锁：sudo chattr +i /etc/zyd-halo/trust_root/master_trust_root.json

# 3. 六项强制核查（全部须通过并归档回传 01_QA）
stat -c "%u:%g %a links=%h type=%F %n" /etc/zyd-halo /etc/zyd-halo/trust_root /etc/zyd-halo/trust_root/master_trust_root.json
# 预期: 0:0 444 links=1 type=regular file
test ! -L /etc/zyd-halo -a ! -L /etc/zyd-halo/trust_root -a ! -L /etc/zyd-halo/trust_root/master_trust_root.json && echo "NO_SYMLINK_OK"
findmnt -no TARGET,FSTYPE,OPTIONS -T /etc/zyd-halo/trust_root/master_trust_root.json
# 预期: ext4 (禁止 9p/drvfs/ntfs/cifs)
sha256sum /etc/zyd-halo/trust_root/master_trust_root.json
sudo -u halo_exec test ! -w /etc/zyd-halo/trust_root/master_trust_root.json && echo "EXECUTOR_RO_OK"
```

---

## 3. 离线三件套工单签发规范（Stage 3 受控测试 vs Stage 5/6 正式 SNAP-1）

1. **严禁手工照抄 `TARGET_MANIFEST_V2_EXAMPLE.json`**（R1-F `OBS-V322-M04-04` 已证旧模板字段漂移）；目标清单草案必须由只读 `freeze-manifest` 生成（待 `06_EDA` v3.2.3 修复模板与 `target_class` 输出）。
2. 负责人离线端分别以三个域分离标签签署三件套：
   - `ZYD-HALO-V320-TARGET-MANIFEST-V1`（或 v3.2.3 冻结域标签）签署 `target_manifest`（含受签名保护的 `target_class`）；
   - `ZYD-HALO-V320-AUTH-GRANT-V1` 签署 `auth_manifest`（绑定 `target_class`、命名空间 `TEST-CAP-*` 或 `SNAP1-FORMAL-*`、唯一 `nonce`、有效期及全部目标工程 SHA-256）；
   - `ZYD-HALO-V320-TRUSTED-BASELINE-V1` 签署 `trusted_baseline`（锚定 `target_manifest_sha256`、`auth_manifest_sha256`、`approval_id`、`nonce` 与 `target_class`）。
3. **测试与正式严格不可互换**：Stage 3 仅签发 `target_class = CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` + `TEST-CAP-*`，严禁将测试快照包装为正式 SNAP-1。

---

## 4. 密钥轮换、紧急吊销与零清账回滚预案

| 运维场景 | 执行步骤 | 抗重放账本铁律 | 验后必检项 |
| :--- | :--- | :--- | :--- |
| **计划内密钥轮换** | 离线生成新 `key_id` -> 经 `01_QA` 带外核验 + 中央锁更新 -> 在 `master_trust_root.json` `keys` 追加新公钥 -> 原子替换安装 `0444 root:root` -> 旧在途授权过期后移除旧密钥 | **严禁清空或修改 `/var/lib/zyd-halo/replay_ledger.json`** | `stat` 6 项属性 + 新旧 SHA-256 归档 |
| **疑似泄露紧急吊销** | 立即将受影响 `key_id` 加入 `revoked_key_ids` 并原子更新 `master_trust_root.json`（若需立即全线熔断，可直接移走 `master_trust_root.json` 至离线归档） | **保留全部历史已消费记录及 `chattr +a` 检查点** | 以 `halo_exec` 实测旧签名立即返回 `*_REVOKED_SIGNING_KEY_ID` (`rc=1`) 或移走后返回 `PRODUCTION_TRUST_ROOT_UNDEPLOYED` (`rc=3`) |
| **部署异常回滚** | 1) 若新公钥/配置异常：原子恢复上一版经 `01_QA` 核验的 `master_trust_root.json` 或移走文件使系统退回 fail-closed `rc=3`；2) 若执行器升级异常：将 `/srv/zyd-halo/ro/executor-*` 切换回上一版经 `01_QA` 签认的只读快照并重启挂载校验 | **严禁重置/删除 `/var/lib/zyd-halo/replay_ledger.json`** | 确认回滚前已消费 `(approval_id, nonce)` 重放仍返回 `rc=1 AUTH_REPLAY_DETECTED` |
