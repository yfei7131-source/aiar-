# ZYD HALO｜HALO EDA Executor v3.2.0 可信授权模型、安全边界与职责划分 (`TRUST_MODEL_AND_BOUNDARY.md`)

**适用版本**：`HALO EDA Executor v3.2.0`（`IC01-R1-C-06`）  
**关闭缺陷**：`V311-TRUST-01`（BLOCKER，独立密码学信任根与抗重放）与 `V311-CLI-02`（HIGH，全部修改入口统一纳管/禁用）  
**重要边界声明**：应用层工具**不能替代操作系统权限隔离与独立工程发布/CI 接纳权限**；单个 Python 工具**无法阻止**已获得宿主操作系统完全写权限的任意外部进程直接覆写本地文件。本文档明确界定工具自身保护边界、OS/工作目录边界及 `01_QA` / `00_MASTER` 独立接纳边界。

---

## 1. 三层安全边界模型（Three-Layer Trust Boundary）

```mermaid
flowchart TB
  subgraph L1["Layer 1｜独立审批与不可变信任根边界（00_MASTER / 中央管理员）"]
    PK["离线私钥（仅 00_MASTER / 中央持有，永不进入 06_EDA 或仓库/ZIP）"]
    TR["OS 受保护只读信任根\n/etc/zyd-halo/trust_root/master_trust_root.json\n(root:root, 0444, 执行者不可写)"]
    PK -->|"离线签发 Ed25519 域分离签名"| ART["签名的 target_manifest / auth_manifest / trusted_baseline"]
  end

  subgraph L2["Layer 2｜HALO EDA Executor v3.2.0 工具自身保护范围（纯验签运行时）"]
    TC["halo_trust_core.py v3.2.0\n仅导入 Ed25519PublicKey（零私钥/零签名代码）"]
    RL["抗重放账本 ReplayLedger（flock 原子锁定 approval_id + nonce）"]
    UM["全部修改入口统一门禁\napply / place / edit-sch / route-region / sipi_router\n（旧代理/旧路由/历史基准禁用，--no-rollback/--no-drc 永久移除）"]
    TX["AtomicMultiFileTransaction\nWAL 日志 + fsync + 中断回滚 + 崩溃恢复 + 落盘前后 SHA256 核验"]
    TR --> TC
    ART --> TC
    TC --> RL --> UM --> TX
  end

  subgraph L3["Layer 3｜操作系统权限与独立 QA / MASTER 接纳边界"]
    OS["OS 权限控制：受保护工程目录只读挂载 / 独立 CI 容器运行\n（防止任意外部进程绕过 Python 工具直接写盘）"]
    QA["01_QA 独立复验与签发 QA_ADMISSION.json\n（使用固定 Commit + 独立信任根 + 原生 KiCad 9.0.9 校验）"]
    M["00_MASTER 唯一正式硬件写入与 SNAP-1/FINAL 接纳"]
    TX --> OS --> QA --> M
  end
```

### 1.1 工具自身能保护什么（In-Scope Guarantees）

1. **密码学身份真实验证（关闭 `V311-TRUST-01`）**：
   - 运行时执行器（`halo_trust_core.py`、`halo_patch_engine_v3.py`、`halo_unified_mutations.py`、`halo_v3_sipi_router.py`、`halo_eda_exec.py`、`patch_engine.py`、`apply_halo_v2_patch.py`）**零私钥、零 `.sign()` 调用**，仅执行 Ed25519 公钥验签。
   - 正式 `apply`、`place`、`edit-sch`、`route-region` 与 `halo_v3_sipi_router` 无条件验证三份独立文件的域分离 Ed25519 签名：
     - `--target-manifest`（域 `ZYD-HALO-V320-TARGET-MANIFEST-V1`），杜绝 `TB-02`（篡改 `.kicad_dru` 后用 `freeze-manifest` 自铸清单）；
     - `--auth-manifest`（域 `ZYD-HALO-V320-AUTH-GRANT-V1`，`halo_master_authorization_v2`），杜绝 `TB-01`（纯 JSON 字符串 `"00_MASTER"` 同步伪造）；
     - `--trusted-baseline`（域 `ZYD-HALO-V320-TRUSTED-BASELINE-V1`，`halo_master_trusted_baseline_v2`），锚定 `auth_manifest_sha256`、`target_manifest_sha256` 与 `nonce`。
   - **零旧版回退**：任何缺失 `signature` 块、使用旧版 `v3.1.1` 纯 JSON、签名比特翻转、跨域名重放、未知或已吊销 `key_id` 均立即拒绝（`rc=1`），零字节变更。
2. **正式模式与隔离测试模式硬隔离**：
   - 默认 **`PRODUCTION`** 模式硬编码读取 `/etc/zyd-halo/trust_root/master_trust_root.json`，验证非符号链接、归属 `uid=0 (root)`、组/其他用户不可写（`mode & 0o022 == 0`）、非 root 执行进程无写权限，且拒绝任何 `TEST-ISOLATED-*` 或 `production_allowed=false` 公钥。
   - 任何 CLI 参数、环境变量（`HALO_TRUST_ROOT`、`HALO_SKIP_SIGNATURE`、`HALO_BYPASS_AUTH`、`HALO_ALLOW_LEGACY_AUTH` 等全部显式拦截并报错 `TRUST_ROOT_ENV_OVERRIDE_PROHIBITED`）、仓内可写配置或补丁字段均**无法**替换正式信任根。
   - 若本地未由独立管理员部署正式信任根，正式模式**默认 fail-closed**，返回 `EXIT_BLOCKED (3)` 与 `PRODUCTION_TRUST_ROOT_UNDEPLOYED`。
   - **`ISOLATED_TEST`** 模式须同时显式指定 `--isolated-test-mode` + `--isolated-test-trust-root`，且仅接受 `root_purpose == "ISOLATED_TEST_ONLY_NOT_PRODUCTION"` 与 `TEST-ISOLATED-*` 测试密钥，**禁止操作任何正式仓库路径**（`research/`、`hardware/`、`contracts/`、`01_hardware_kicad/`、`EDA-02/baseline_locked/` 等），并在输出中永久标记 `production_trust_root_verified = false`。
3. **重放防护与时间窗约束**：
   - 强制 `issued_utc <= now_utc < expires_utc`，强制 `nonce` 格式校验，并在排他文件锁（`fcntl.flock`）保护的 `ReplayLedger` 中记录已消费 `(approval_id, nonce, auth_manifest_sha256)`，二次提交同一有效授权立即拒绝 `AUTH_REPLAY_DETECTED`。
4. **全修改入口统一纳管与禁用（关闭 `V311-CLI-02`）**：
   - 移除 `place --no-rollback` 与 `--no-drc`；`place`、`edit-sch`、`route-region`、`apply-patch`、`apply` 全部经同一 7 阶段管线；旧版 `halo_v2_hybrid_router.py`、历史基准脚本与无令牌直接调用 `router_6l_hdi.execute_region_routing()` 全部禁用；`eda02_harness.py` 改为隔离副本只读审计。
5. **多文件原子事务与崩溃恢复**：
   - `AtomicMultiFileTransaction` 采用 `PREPARED -> COMMITTING -> COMMITTED_VERIFIED / ROLLED_BACK_VERIFIED` 预写日志（WAL）+ `fsync` + 备份恢复 + `recover_incomplete_transactions()` 崩溃恢复，并在提交/回滚后对每个文件实际复算落盘 SHA-256。

### 1.2 工具自身无法单独替代什么（Out-of-Scope OS & Governance Boundaries）

1. **宿主操作系统与文件系统完全权限威胁**：若某进程拥有执行目录或正式工程目录的宿主 OS 写权限（如 `root` 或同 UID 任意脚本直接执行 `rm`/`cat > file.kicad_pcb` 或直接修改 `halo_patch_engine_v3.py` 源码），单个应用层 Python 脚本**不可能**在用户态阻止该行为。因此生产部署必须配合：
   - 操作系统级只读权限（`/etc/zyd-halo/trust_root/` 仅 `root` 可写；执行者以非特权独立账号运行）；
   - 受控 CI/只读容器挂载执行器固定 Commit 代码（`01_QA` 验证执行器代码 SHA-256 与 Git Commit 一致性）。
2. **独立工程接纳与 QA 签认边界**：
   - `06_EDA` 运行隔离测试通过仅证明工具候选代码逻辑与对抗用例成立，**绝不等同于生产安全准入**；
   - 生产安全准入必须由 `01_QA` 在独立环境中基于固定 Commit、独立密钥/信任根与原生 KiCad `9.0.9` 复跑后签发 `QA_ADMISSION.json`；
   - 正式硬件工程接纳、版本冻结与 `SNAP-1` 发布仅属于 `00_MASTER` 与中央管理权限。
