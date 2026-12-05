# ZYD HALO｜01_QA 独立验收与复验指南 (`QA_INDEPENDENT_ADMISSION_GUIDE.md`)

**被测对象**：`HALO EDA Executor v3.2.0`（分支 `agent/eda-03`，PR `#13`）  
**整改基线**：相对 `v3.1.1`（`2f10094287a22597fafaa8f1b5ff03bcb714f80b`）及 `01_QA` 独立复测证据（`4bd8abcdc814e5bc62783452b7a6b22d495df809`）  
**核心原则**：`06_EDA` **严禁**自我签认准入（`qa_admission_self_signed = false`）；本指南提供固定 Commit、独立信任根、全部负向反例、合法签名正例与全部修改入口的独立复验步骤，供 `01_QA` 在独立环境中裁定 `PASS` / `REWORK` / `BLOCKED`。

---

## 1. 复验环境与固定基线检查

```bash
# 1. 拉取并检出固定候选 Commit（以 PR #13 及 08_GITHUB/GITHUB_SYNC_RECORD.json 中最新 Commit 为准）
git fetch origin agent/eda-03
git checkout <FINAL_V320_COMMIT_SHA>

# 2. 确认原生工具版本（必须为 KiCad 9.0.9 + cryptography Ed25519）
kicad-cli --version    # 预期: 9.0.9
python3 -c "import pcbnew, cryptography; print(pcbnew.Version(), cryptography.__version__)"

# 3. 核对核心源码 SHA-256 与只读静态审计（验证运行时代码零私钥/零 .sign() 调用）
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
cd ../../..
grep -rnE "Ed25519PrivateKey|\.sign\(|private_bytes" \
  engineering/eda/EDA-03/tools/ engineering/eda/tools/ engineering/eda/EDA-02/scripts/
# 预期：无任何命中（0 字节输出）
```

---

## 2. 一键运行历史 22 项回归 + 新增 19 项对抗/入口/多文件事务套件

```bash
# 1. 历史 22 项原生 KiCad 9.0.9 回归（已迁移至隔离签名夹具，断言零削弱）
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. 新增 19 项对抗性安全、全部修改入口与多文件原子事务测试（含 TB-01 / TB-02 / TB-05 原生复验）
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v320_security_and_entrypoints.py

# 3. 一键全量复现与仓内范围隔离核验
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```

---

## 3. `01_QA` 独立密钥与信任根对抗复验矩阵（不依赖 `06_EDA` 测试密钥）

建议 `01_QA` 在独立临时目录中用自己的脚本独立生成一对 Ed25519 密钥（`TEST-ISOLATED-QA01-INDEP-01`），仅将公钥写入独立 `qa_trust_root.json`，然后逐项验证：

1. **生产模式 Fail-Closed 检查（无 `--isolated-test-mode`）**：
   - 在未部署 `/etc/zyd-halo/trust_root/master_trust_root.json` 的环境下调用 `apply` / `place` / `edit-sch` / `route-region` / `halo_v3_sipi_router.py`；
   - **预期**：全部返回 `exit_code = 3`、`failure_code = "PRODUCTION_TRUST_ROOT_UNDEPLOYED"`，输入与哨兵输出文件 SHA-256 **100% 不变**。
   - **可选（容器 root 环境）**：由 `01_QA` 以 `root` 部署只读 `0444` `/etc/zyd-halo/trust_root/master_trust_root.json`（含 `01_QA` 生产模拟公钥，`production_allowed: true`），再以非特权账号运行正式模式，验证：
     - 放行 `01_QA` 合法私钥签发的授权；
     - 拦截 `06_EDA` 或任意攻击者自签/伪造/篡改/重放请求；
     - 拦截 `HALO_TRUST_ROOT=...` 环境变量替换及 `TEST-ISOLATED-*` 测试密钥混入。
2. **`TB-01` / `TB-02` 实证反例复验（关闭 `V311-TRUST-01`）**：
   - 使用旧版 `v3.1.1` 纯 JSON `"00_MASTER"` 同步伪造 `--auth-manifest` + `--trusted-baseline` + `--target-manifest` -> **预期拒绝**（`*_UNSIGNED_REJECTED`）；
   - 放松 `.kicad_dru` 至 `0.05 mm` 并调用 `freeze-manifest` -> **预期输出标注 `UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE`**，传入 `apply` 立即拒绝（`TARGET_MANIFEST_UNSIGNED_REJECTED`）；
   - 用攻击者自生成 Ed25519 私钥签署全套 3 个文件（无论使用未知 `key_id` 或冒充可信 `key_id`）-> **预期拒绝**（`UNKNOWN_SIGNING_KEY_ID` / `SIGNATURE_INVALID`）；
   - 合法签名授权执行成功一次后原样重放 -> **预期拒绝**（`AUTH_REPLAY_DETECTED`）。
3. **全部修改入口旁路复验（关闭 `V311-CLI-02`）**：
   - `halo_eda_exec.py place ... --no-rollback` -> **预期拒绝 rc=`2`**（参数已彻底移除）；
   - `halo_eda_exec.py edit-sch ... --rename-label GND=GND_HIJACKED` -> 未签名拒绝 rc=`2`；即便在隔离模式签名，违反原理图-PCB 一致性门禁也会原子回滚（`SCHEMATIC_VERIFICATION_GATES_FAILED`）；
   - `halo_eda_exec.py route-region` 无签名清单 -> 拒绝 rc=`2`；
   - `halo_v2_hybrid_router.py` / `run_eda01_benchmarks.py` / `run_phase_ab_isolated_experiments.py` -> 全部禁用（`rc=1`）；
   - Python 直接调用 `router_6l_hdi.execute_region_routing()` 无 `StageTransactionContext` -> 抛出 `PermissionError: DIRECT_UNAUTHENTICATED_PCB_WRITE_PROHIBITED`；
   - `eda02_harness.py` 对隔离副本执行审计 -> 验证输入 PCB 前后 SHA-256 **100% 不变**。
4. **多文件原子事务与崩溃恢复复验**：
   - 调用 `apply_patch_v3(..., tx_fail_after_index=0)` 验证中途中断自动回滚、输出与侧车文件恢复至精确修改前 SHA-256，且单次 `nonce` 不被误消耗；
   - 验证 `recover_incomplete_transactions()` 可从模拟崩溃留下的 `COMMITTING` WAL 日志精确恢复所有文件。

---

## 4. 剩余风险与独立 QA 准入前置条件

1. **工具候选代码准入 vs 生产部署准入分离**：
   - 本轮 `v3.2.0` 已在隔离测试信任根与生产 fail-closed 模式下完成全部代码整改与实测验证，供 `01_QA` 独立复验工具安全性；
   - **生产可信根部署状态仍为 `BLOCKED`**：正式投产使用前，必须由独立管理方（`00_MASTER` / 中央安全管理员）按 `TRUST_ROOT_DEPLOYMENT_GUIDE.md` 在 OS 受保护只读路径 `/etc/zyd-halo/trust_root/master_trust_root.json` 完成生产公钥部署，并在中央 `main` 登记信任根 SHA-256。
2. **OS/CI 运行时边界**：生产流水线须以非特权账号运行 `HALO EDA Executor v3.2.0`，并将 `/etc/zyd-halo/trust_root/` 与固定 Commit 工具目录设为执行者只读。
3. **正式硬件布线门禁**：在 `01_QA` 签发 `QA_ADMISSION.json (PASS)`、独立管理方部署正式信任根且 `00_MASTER` 正式发布 `SNAP-1` 前，维持禁止正式 PCB 布线。
