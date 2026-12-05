# ZYD HALO｜正式可信根部署指南与最小审批方部署条件 (`TRUST_ROOT_DEPLOYMENT_GUIDE.md`)

**当前本地正式可信根部署状态**：**`BLOCKED`**（`PRODUCTION_TRUST_ROOT_UNDEPLOYED` — 本地未部署由独立管理方保护的 `/etc/zyd-halo/trust_root/master_trust_root.json`，正式模式已实测按设计 fail-closed 返回退出码 `3`）。  
**红线声明**：`06_EDA` **严禁**自行生成生产私钥或部署生产可信根来证明独立授权成立；以下指南仅供独立审批方（`00_MASTER` / 中央安全管理员）及独立复验方（`01_QA`）在受控生产或 CI 环境中执行。

---

## 1. 独立审批方所需最小部署条件（Minimum Deployment Prerequisites）

要将 `HALO EDA Executor v3.2.0` 从当前 `BLOCKED`（待部署）切入正式生产可执行状态，需满足以下 5 项最小条件：

1. **独立离线密钥生成（由 `00_MASTER` / 中央安全管理员执行，脱离 `06_EDA` 宿主/工作区）**：
   - 生成 Ed25519 生产密钥对（私钥仅存于审批方离线受保护介质或 KMS/HSM，**严禁提交至 Git 或写入执行者可访问目录**）。
   - 分配符合规范的生产 `key_id`（严禁以 `TEST` 开头，例如 `MASTER-PROD-ED25519-2026Q4`），设置 `signer_role: "00_MASTER"`、`production_allowed: true` 与有效起止时间 `not_before_utc` / `not_after_utc`。
2. **操作系统级受保护可信根部署（仅 `root` / 独立管理员可写，执行者账号仅只读）**：
   - 将仅含公钥的 `master_trust_root.json` 部署至执行器硬编码路径：
     `/etc/zyd-halo/trust_root/master_trust_root.json`
   - 强制权限与所有权要求（`halo_trust_core.py` 运行时校验）：
     - 文件与父目录均不得为符号链接；
     - 文件与父目录属主均为 `uid=0 (root)`；
     - 权限必须为 `0444`（文件）与 `0755`（目录），禁止组/其他写权限（`mode & 0o022 == 0`）；
     - 实际运行 `HALO EDA Executor` 的系统账号必须为非 `root` 账号（确保 `os.access(trust_root, os.W_OK) == False`）。
3. **中央基线锚定（Git `main` 固化公钥指纹）**：
   - 将 `/etc/zyd-halo/trust_root/master_trust_root.json` 的 SHA-256 及每个生产公钥的 `public_key_sha256` 登记在中央管理 `main` 分支的治理锁文件中，供 `01_QA` 在独立复验时核对部署一致性。
4. **独立持久化抗重放账本目录**：
   - 创建并授权执行者账号可写但不可被外部任意篡改的持久化抗重放账本目录 `/var/lib/zyd-halo/`（默认路径 `/var/lib/zyd-halo/replay_ledger.json`），或在受控 CI 中通过 `--replay-ledger` 挂载持久化账本卷。
5. **审批方离线签发流程**：
   - `00_MASTER` 发布正式 `SNAP-1` 后：
     1. 运行只读 `freeze-manifest` 获取草稿目标清单（含全部 10+ 项 SHA-256）；
     2. 使用离线 `00_MASTER` Ed25519 私钥按域 `ZYD-HALO-V320-TARGET-MANIFEST-V1` 签署 `target_manifest`；
     3. 按需编制 `halo_master_authorization_v2`（绑定目标工程全部 SHA、允许操作、对象 UUID/范围、唯一 `nonce` 与有效时间窗），按域 `ZYD-HALO-V320-AUTH-GRANT-V1` 签署；
     4. 编制 `halo_master_trusted_baseline_v2` 锚定 `auth_manifest_sha256`、`target_manifest_sha256` 与 `nonce`，按域 `ZYD-HALO-V320-TRUSTED-BASELINE-V1` 签署。

---

## 2. 独立管理员部署参考命令（Linux / WSL2 / CI 容器）

```bash
# 1. 由 root / 独立管理员创建受保护目录（执行者账号仅只读）
sudo install -d -m 0755 -o root -g root /etc/zyd-halo/trust_root
sudo install -d -m 0750 -o halo_exec -g halo_exec /var/lib/zyd-halo

# 2. 将审批方离线导出的仅公钥信任根写入受保护路径（示例结构见 templates/TRUST_ROOT_EXAMPLE_SCHEMA.json）
sudo install -m 0444 -o root -g root /path/from/admin/master_trust_root.json \
  /etc/zyd-halo/trust_root/master_trust_root.json

# 3. 核验属主、权限与 SHA-256（供中央 main 与 01_QA 登记）
stat -c "%u:%g %a %n" /etc/zyd-halo/trust_root /etc/zyd-halo/trust_root/master_trust_root.json
sha256sum /etc/zyd-halo/trust_root/master_trust_root.json
```

---

## 3. 密钥轮换与紧急吊销机制

- **密钥轮换**：在 `master_trust_root.json` 的 `keys` 数组中追加新 `key_id` 公钥并由管理员更新部署；旧密钥可保留至在途授权自然过期。
- **紧急吊销**：将泄露或作废的 `key_id` 加入 `revoked_key_ids` 数组并更新 `/etc/zyd-halo/trust_root/master_trust_root.json`；执行器在验签前立即拦截并返回 `*_REVOKED_SIGNING_KEY_ID`（`rc=1`）。
- **测试密钥隔离防串用**：执行器在正式模式下硬拒绝任何 `key_id` 以 `TEST` 开头或 `production_allowed != true` 的公钥（`TEST_KEY_REJECTED_IN_PRODUCTION`）。
