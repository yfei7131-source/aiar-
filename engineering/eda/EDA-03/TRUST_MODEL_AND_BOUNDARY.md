# ZYD HALO｜HALO EDA Executor v3.2.1 安全边界模型、文件系统约束与职责划分 (`TRUST_MODEL_AND_BOUNDARY.md`)

**适用版本**：`HALO EDA Executor v3.2.1`（`IC01-R1-D-06`）  
**定向关闭缺陷**：`V320-PATH-01`（BLOCKER）、`V320-PATH-02`（HIGH）、`V320-API-03`（MEDIUM）、`V320-DEPLOY-01`（软件可验证部分；生产部署仍 `BLOCKED`），并完整保留 `V311-TRUST-01` 与 `V311-CLI-02` 全部闭环控制。  
**核心原则**：**绝不把 Python 用户态路径检查等同于操作系统安全隔离**。本文档严格区分三类安全边界，并如实声明 Windows 与 WSL2 文件系统的真实语义差异及不支持模式。

---

## 1. 三类安全边界（Three Explicit Security Boundaries）

### 边界一：执行器内部授权与文件访问控制（Boundary 1 — Application / Python Runtime）
由 [halo_trust_core.py](tools/halo_trust_core.py) (`v3.2.1`) 统一集中实现，所有实际写入入口与辅助输出调用同一策略，不逐入口复制分化逻辑：
1. **默认拒绝路径与工作树边界（关闭 `V320-PATH-01`）**：
   - `is_formal_protected_path()` 对**词法规范路径**、**符号链接解引用真路径 (`realpath`)** 及**相对路径片段**同时检测：覆盖 `engineering/master_r5_r6_r3`、`engineering/{qa,fw,me,scm,sw}`、`engineering/eda/EDA-02/baseline_locked`、`contracts`、`research`、`hardware`、`mechanical`、`firmware`、`sourcing`、`01_hardware_kicad` 以及通过 `.git`（目录或 worktree 文件）或项目标记检测到的**任意相邻 Git worktree / 仓库镜像**。
   - `--isolated-test-mode`、内部 `StageTransactionContext` 与 `eda02_harness.force_refill_zones_kicad9()` 全部改为**严格白名单（Allowlist）**：`validate_isolated_sandbox_path()` 仅放行严格位于系统临时目录（`tempfile.gettempdir()`）内、且**无任何符号链接组件、无硬链接（`st_nlink > 1`）、无任意外层 `.git` 工作树或仓库根、且非受保护正式路径**的隔离沙箱副本。
2. **全部辅助输出与防重放账本统一受控（关闭 `V320-PATH-02`）**：
   - `validate_auxiliary_output_path()` 与 `safe_write_auxiliary_file()` 统一管控 `freeze-manifest --out`、`export --out`、`--report`、`--out-dir`、`--workdir`、`--replay-ledger`、`check-mech --out`、`check-drc --out-dir`、`mechanical_guard --out`、`qa_bridge --out-dir`、`eda02_harness`、`score_eda02`、`easyeda_offline_bench`。
   - 禁止覆盖任何正式受保护目录、相邻工作树、本工作树 `engineering/eda/` 之外区域、任何 KiCad/治理核心工件（`.kicad_pcb/.kicad_sch/.kicad_pro/.kicad_dru/.kicad_sym/.kicad_mod/.py/BASELINE_LOCK.json/SHA256SUMS.txt/QA_ADMISSION.json`）、以及任何当前只读输入文件（按路径与 OS `(st_dev, st_ino)` 双重比对）。
   - `ReplayLedger` 额外拒绝覆盖已存在的非 `halo_replay_ledger` JSON 文件（`REPLAY_LEDGER_NON_LEDGER_FILE_OVERWRITE_FORBIDDEN`）。
3. **API 能力令牌边界（关闭 `V320-API-03`）**：
   - `StageTransactionContext` 禁用直接公开构造（直接实例化即抛出 `PermissionError: DIRECT_STAGE_CONTEXT_INSTANTIATION_PROHIBITED`），仅能通过上下文管理器 `open_verified_stage_context(stage_dir, auth_info, operation)` 基于 `verify_signed_authorization_bundle()` 签发的运行时证明令牌在受控临时沙箱内签发，退出作用域后立即吊销并从活跃注册表移除。
   - **诚实边界声明**：进程内 Python 能力令牌可防止未授权/误用 API 绕过与直接构造伪造（Boundary 1），**不能**防御同 UID / 同 Python 进程内已获得任意代码执行（RCE）权限的攻击者篡改内存对象；后者属于 Boundary 2 操作系统与进程隔离范畴。
4. **多文件原子事务、竞态防御与受控恢复**：
   - `AtomicMultiFileTransaction` 强制 `allowed_root` 范围收敛、`readonly_baseline_paths` 排除、父目录 `(st_dev, st_ino)` 锚定，并在 POSIX 上通过 `dir_fd`（`O_RDONLY | O_DIRECTORY | O_NOFOLLOW`）+ `O_CREAT | O_EXCL | O_NOFOLLOW` + `os.replace(..., src_dir_fd=dir_fd, dst_dir_fd=dir_fd)` 防御检查与写入之间的目录替换 / 符号链接 TOCTOU 竞态。
   - `recover_incomplete_transactions()` 拒绝符号链接/硬链接日志、拒绝任何逃逸出 `allowed_root` 的恢复路径（`RECOVERY_SCOPE_ESCAPE_REJECTED`）、并在恢复前强校验备份文件 `sha256 == pre_sha256`（`RECOVERY_BACKUP_SHA_MISMATCH`）。

---

### 边界二：操作系统与独立 Worktree 实际权限隔离（Boundary 2 — OS / Filesystem / Host）
1. **Python 路径检查不是 OS 隔离**：若外部进程拥有宿主同一 UID 或 `root` 对正式仓库目录、相邻 worktree 或执行器源码本身的操作系统写权限，任何 Python 应用层逻辑都无法阻止其直接调用系统调用改写磁盘文件。
2. **Windows NTFS 与 WSL2（DrvFs / ext4）文件系统真实能力矩阵**：

| 机制 / 风险面 | WSL2 原生 ext4 / tmpfs（如 `/etc`, `/tmp`） | WSL2 `/mnt/<drive>`（DrvFs / 9p 挂载 NTFS） | 原生 Windows NTFS | `v3.2.1` 执行策略 |
| :--- | :--- | :--- | :--- | :--- |
| `O_DIRECTORY \| O_NOFOLLOW` + `dir_fd` 原子替换 | **完整支持**（强防目录替换 TOCTOU） | 依赖 9p 转换层，语义弱于原生 ext4 | 不支持 POSIX `dir_fd` | 生产运行与沙箱优先在原生 POSIX 文件系统执行；检测到目录 inode 漂移即失败回滚 |
| `st_uid == 0` / `0444` 不可写权限校验 | **完整支持**（真实 Linux UID/mode） | 合成挂载元数据，**不可作为生产信任根隔离依据** | 无 POSIX UID=0 | **明确拒绝**：生产信任根若解析到 `/mnt/` 或 `9p`/`drvfs`/`ntfs`/`vfat`，直接 fail-closed 返回 `rc=3`（`PRODUCTION_TRUST_ROOT_UNSUPPORTED_FS`） |
| 硬链接检测（`st_nlink > 1`） | **完整支持** | 依赖 DrvFs 透传（跨盘不可硬链接） | NTFS 支持 `st_nlink` | 统一拒绝 `st_nlink > 1`（`HARDLINK_WRITE_TARGET_PROHIBITED`） |
| 跨进程文件锁（`fcntl.flock`） | **完整支持** | 仅限 WSL 内核侧可见，不与 Windows 原生进程互斥 | 无 `fcntl` | 生产防重放账本 `/var/lib/zyd-halo/replay_ledger.json` 必须部署在原生 POSIX 分区 |
| 独立 Worktree 强隔离 | 须配合独立 OS 账号 / 只读挂载 / 独立容器 | 共享 Windows 用户权限 | 共享 Windows 用户权限 | 正式生产运行须使用独立非特权执行账号 + 只读挂载执行器源码与外部基线目录 |

---

### 边界三：独立签发者、可信根与生产授权控制（Boundary 3 — Offline Custody & Governance）
1. **纯验签执行器**：全部运行时模块（`halo_trust_core.py` 等 7+ 运行时模块）仅导入 `Ed25519PublicKey`，零私钥/零签名能力。
2. **固定 OS 保护生产可信根（`V320-DEPLOY-01`）**：
   - 默认 `PRODUCTION` 模式硬编码读取 `/etc/zyd-halo/trust_root/master_trust_root.json`（原生 POSIX 分区、`root:root`、`0444`、非符号链接、非硬链接、执行账号不可写）。
   - 未由独立管理员与 `00_MASTER` / `01_QA` 线下核验部署前，正式模式无条件 fail-closed 返回 **`rc=3`（`PRODUCTION_TRUST_ROOT_UNDEPLOYED`）**，生产部署状态维持 **`BLOCKED`**。
   - 本窗口（`06_EDA`）严禁自行生成生产私钥、严禁自行部署 `/etc/zyd-halo/trust_root/master_trust_root.json`、严禁自签 `01_QA` 准入。
3. **独立验收与放行边界**：
   - 隔离沙箱测试通过仅验证 `CODE` 与 `ISOLATED_TEST`；正式生产准入必须同时满足 `DEPLOYMENT=DEPLOYED`（独立管理员部署真实可信根与 `/var/lib/zyd-halo/`）及 `QA_ADMISSION=PASS`（`01_QA` 独立复验签认）。
