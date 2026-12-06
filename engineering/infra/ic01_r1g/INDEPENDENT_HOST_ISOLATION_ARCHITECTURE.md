# ZYD HALO｜IC01-R1-G-INFRA 独立宿主隔离、只读持久化与账本恢复架构方案 (`INDEPENDENT_HOST_ISOLATION_ARCHITECTURE.md`)

> **适用阶段声明**：本文档为 **`IC01-R1-G-INFRA` 方案设计与实施蓝图**，本轮**未执行任何实际部署、提权、系统修改、公钥安装或宿主重启**。下文全部命令与单元配置仅在**负责人另行批准独立宿主方案、新版 EDA（v3.2.3 候选）通过 `01_QA` 独立代码复验且离线公钥完成带外指纹核验后**，由受信独立管理员（`INDEPENDENT_INFRA`）在独立目标宿主上执行。

---

## 1. 最小成本、实际可落地的独立宿主路线决策

结合本轮非侵入只读预检实证（本机 Windows 11 Pro 物理内存 `15.73 GB`、当前可用仅 `0.83 GB`，`Microsoft-Hyper-V` 当前 `Disabled (InstallState=2)`，VirtualBox/VMware/Docker/Podman/QEMU 均未安装，Windows 与 WSL2 均已有 OpenSSH 客户端）：

1. **首选方案（`OPT-A1` / `OPT-A2` — 独立管理原生 Ubuntu 24.04 LTS x86_64 Linux 宿主）**：
   - **`OPT-A1`（自有闲置 x86_64 PC / Mini-PC 裸机，若负责人手头有则 ¥0 增量现金，可用性当前 `UNKNOWN`）**：最小 TCB，彻底移除 Windows 宿主、`wsl -u root`、DrvFs 及第三方云 Hypervisor。
   - **`OPT-A2`（单租户独立低成本 Ubuntu 24.04 x86_64 云 VPS，2 vCPU / 4 GB RAM / 40 GB SSD，~¥30–¥80/月，按需启用，可用性/预算当前 `UNKNOWN`）**：零本地内存压力、零工作站重启、通过现有 `ssh` 即刻接入；须明确云厂商控制面处于 Host TCB 内（开启云控制台 MFA，且 L4 离线签名私钥永不接触 VPS）。
2. **零现金备选方案（`OPT-B` — 本机 Windows 11 Pro 独立 Hyper-V Generation-2 Ubuntu 24.04 无头 VM）**：
   - 仅在“无闲置物理机、零云预算、且负责人独占信任本机提权 Windows Administrator 身份”时采用。
   - 强制前置硬化：
     - 由负责人以提权 Windows Administrator 启用 `Microsoft-Hyper-V` 并执行计划内重启；
     - 在 Windows 宿主机配置 `.wslconfig` 限制 WSL2 内存上限（例如 `memory=4GB`），为无头 Ubuntu 24.04 VM 分配 `2–4 GB` RAM 及 `D:\` 上 `25–30 GB` 动态 VHDX；
     - **强制 VHDX NTFS ACL 锁定**：使用 `icacls <VHDX_DIR> /inheritance:r /grant:r "NT AUTHORITY\SYSTEM:(OI)(CI)F" "BUILTIN\Administrators:(OI)(CI)F"`，彻底拒绝非提权本地普通会话（含全部本地 Agent 窗口）读写 VHDX；
     - **强制禁用一切共享通道**：关闭 Hyper-V Enhanced Session 磁盘重定向、关闭 Guest Services 文件复制、不配置任何 SMB/DrvFs 共享文件夹。
3. **明确淘汰方案**：`OPT-C`（现有 WSL2 内部加固）与 `OPT-D`（WSL2 内嵌套 KVM/容器）均无法阻断同 Windows 会话 `wsl -u root`，**禁止用于 Stage 2–7 生产准入**。

---

## 2. 独立宿主 OS 身份与访问控制设计（L2）

在独立 Ubuntu 24.04 LTS（原生 `ext4`）宿主上建立 **3 个严格分离的 OS 身份**：

| OS 账号 | 角色 | UID/Shell/SSH | `sudo` 权限 | 访问边界 |
| :--- | :--- | :--- | :---: | :--- |
| **`infra_admin`** | 受信独立宿主管理员（`INDEPENDENT_INFRA`） | 独立 SSH Ed25519 公钥登录（禁止密码登录、禁止 `PermitRootLogin yes`），私钥由管理员离线/口令保护且绝不存于在线 Agent 工作站 | 有（受控审计 `sudo`） | 安装固定 Commit 只读树、维护 `systemd` 挂载单元、安装经 `01_QA` 核验的公钥文件、维护只追加审计日志 |
| **`qa_auditor`** | 独立验收方（`01_QA`） | 独立 SSH 公钥登录，只读审计组 | **无**（或仅允许 `sudo -u halo_exec` 触发经审批的受控测试脚本，零写权限） | 独立核查 `stat`/`findmnt`/`sha256sum`、验证 `master_trust_root.json`、检查账本与审计记录、执行正负向验收 |
| **`halo_exec`** | 专用 EDA 执行器账号 | 系统账号 `--system --home-dir /nonexistent --shell /usr/sbin/nologin`，`DenyUsers halo_exec` 禁止 SSH | **无** | 仅可写 `/var/lib/zyd-halo`、`/var/tmp/zyd-halo-sandbox`、`/srv/zyd-halo/controlled-test-workspace`（以及经授权单次发布目标卷） |

---

## 3. 原生 POSIX `ext4` 目录拓扑与重启持久化只读挂载（L3）

### 3.1 目录权限与文件系统拓扑（100% 原生 `ext4`，零 DrvFs）

| 路径 | 文件系统 / 挂载 | 属主与模式 | 保护机制与用途 |
| :--- | :--- | :--- | :--- |
| `/etc/zyd-halo` | `ext4` | `0:0 0755` | 生产信任根父目录（非符号链接） |
| `/etc/zyd-halo/trust_root` | `ext4` | `0:0 0755` | 信任根目录（非符号链接） |
| `/etc/zyd-halo/trust_root/master_trust_root.json` | `ext4` | `0:0 0444`, `nlink=1` | 仅在 M03 公钥带外核验 + 中央锁登记后安装；可选 `chattr +i` 防意外改写（轮换/撤销时由管理员先 `-i` 再原子 `install` 替换再 `+i`） |
| `/srv/zyd-halo/src/{executor-v323,formal-baseline,central-governance}` | `ext4` | `/srv/zyd-halo/src` 为 `0:0 0700`；内部文件 `0:0 0444/0555` | 隐藏只读源目录（`halo_exec` 与 `qa_auditor` 均不可遍历）；由固定 Commit 经 `git archive` 生成并核对 SHA-256 |
| `/srv/zyd-halo/ro/executor-v323` | `ext4 (bind,ro,nosuid,nodev)` | `0:0 0555` | 固定经 `01_QA` 复验的 EDA 执行器只读视图；`halo_exec` 与 `root` 写入均返回 `EROFS` |
| `/srv/zyd-halo/ro/formal-baseline` | `ext4 (bind,ro,nosuid,nodev,noexec)` | `0:0 0555` | 固定 `contracts/` 与 `engineering/master_r5_r6_r3/` 内核只读视图；Stage 2–4 全程不可写 |
| `/srv/zyd-halo/ro/central-governance` | `ext4 (bind,ro,nosuid,nodev,noexec)` | `0:0 0555` | 固定中央治理决策与公钥指纹锁只读视图 |
| `/srv/zyd-halo/controlled-test-workspace` | `ext4 (rw,nosuid,nodev,noexec)` | `halo_exec:halo_exec 0700` | Stage 3 受控测试快照独立可写区（完全脱离正式路径、无 `.git`） |
| `/var/tmp/zyd-halo-sandbox` | `ext4 (rw,nosuid,nodev,noexec)` | `halo_exec:halo_exec 0700` | 执行器临时暂存与原子事务 staging 目录（通过 `TMPDIR=/var/tmp/zyd-halo-sandbox` 传入） |
| `/var/lib/zyd-halo` | `ext4 (rw,nosuid,nodev,noexec)` | `halo_exec:halo_exec 0700` | 持久化抗重放账本目录（`/var/lib/zyd-halo/replay_ledger.json`，支持 `fcntl.flock` + `fsync`，**永不清空**） |
| `/var/log/zyd-halo-audit` | `ext4` | `0:0 0755`；`ledger_checkpoints.jsonl` 为 `0:0 0644` + `chattr +a` | 管理员侧只追加账本单调性检查点与执行审计日志（`halo_exec` 不可删改） |

### 3.2 重启后自动恢复的 `systemd` 持久化只读挂载单元

为彻底关闭 R1-F 暴露的 `T4`（运行时 bind mount 重启失效），在独立 Linux 宿主部署 3 个原生 `systemd` `.mount` 单元（替代易失效的手工命令）：

```ini
# /etc/systemd/system/srv-zyd\x2dhalo-ro-executor\x2dv323.mount
[Unit]
Description=ZYD HALO Pinned EDA Executor Read-Only Bind Mount
After=local-fs.target
Before=multi-user.target

[Mount]
What=/srv/zyd-halo/src/executor-v323
Where=/srv/zyd-halo/ro/executor-v323
Type=none
Options=bind,ro,nosuid,nodev

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/srv-zyd\x2dhalo-ro-formal\x2dbaseline.mount
[Unit]
Description=ZYD HALO Formal Hardware Baseline and Contracts Read-Only Bind Mount
After=local-fs.target
Before=multi-user.target

[Mount]
What=/srv/zyd-halo/src/formal-baseline
Where=/srv/zyd-halo/ro/formal-baseline
Type=none
Options=bind,ro,nosuid,nodev,noexec

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/srv-zyd\x2dhalo-ro-central\x2dgovernance.mount
[Unit]
Description=ZYD HALO Central Governance Read-Only Bind Mount
After=local-fs.target
Before=multi-user.target

[Mount]
What=/srv/zyd-halo/src/central-governance
Where=/srv/zyd-halo/ro/central-governance
Type=none
Options=bind,ro,nosuid,nodev,noexec

[Install]
WantedBy=multi-user.target
```

> **内核细节说明**：在 Linux 挂载语义中，单个 `mount --bind -o ro` 在旧版 `mount` 实现中可能忽略 `ro`，而现代 `systemd`（Ubuntu 24.04 `util-linux 2.39+`）在 `.mount` 单元处理 `Options=bind,ro,...` 时自动执行二阶段 `remount,ro,bind`。为绝对稳妥，仍强制配置下述 **fail-closed 启动前守卫** 核查 `findmnt` 实际内核挂载选项中必含 `ro`！

---

## 4. 持久化抗重放账本、防静默清空与重启恢复机制

1. **连续不清空硬约束（GUARD-3）**：
   - `/var/lib/zyd-halo/replay_ledger.json` 位于原生 `ext4` 分区，**在 Stage 3 -> Stage 4 -> Stage 5 -> Stage 6 -> Stage 7 之间、宿主重启前后、以及任何配置回滚过程中绝对禁止删除、清空或覆盖重置**。
   - 测试与正式授权通过经签名绑定的独立命名空间（`TEST-CAP-*` vs `SNAP1-FORMAL-*`）与 `target_class` 字段共存于同一连续账本，确保历史测试工单与历史正式工单均永久防重放。
2. **管理员侧只追加单调性检查点（防止被攻破的 `halo_exec` 截断自身账本）**：
   - 因为 `halo_exec` 必须对 `/var/lib/zyd-halo/replay_ledger.json` 持有写权限以追加已消费 nonce，若仅靠文件系统权限，被攻破的 `halo_exec` 理论上可截断账本。
   - **架构级缓解**：在每次受控执行前后，由 `root` 侧封装器（或 `systemd` `ExecStartPre`/`ExecStartPost`）读取 `/var/lib/zyd-halo/replay_ledger.json`，向仅 `root` 可写且设置 `chattr +a`（内核只追加属性）的 `/var/log/zyd-halo-audit/ledger_checkpoints.jsonl` 写入一条检查点记录：
     `{"ts_utc": "...", "ledger_sha256": "...", "consumed_count": N, "consumed_keys_digest": "<sha256 of sorted (approval_id,nonce)>"}`
   - 每次执行前的 **Fail-Closed 守卫** 强制校验：当前账本的已消费 `(approval_id, nonce)` 集合必须是上一条 `chattr +a` 检查点记录的**超集**（单调不减）；若发现任何条目减少或账本消失，守卫**立即中断执行并触发安全告警（`LEDGER_TAMPER_OR_RESET_DETECTED`）**！
3. **重启恢复与 Fail-Closed 执行前守卫（`halo-preflight-verify` 逻辑规范）**：
   每次宿主重启后以及任何 `halo_exec` 执行前，必须通过以下 7 项检查，任一项失败立即 `exit 3 (BLOCKED)`：
   1. 检查 3 个 `/srv/zyd-halo/ro/*` 均为活跃挂载点（`mountpoint -q`），`FSTYPE=ext4`，且 `OPTIONS` 逗号分词精确包含 `ro`；
   2. 检查 `/etc/zyd-halo/trust_root`、`/var/lib/zyd-halo`、`/srv/zyd-halo/controlled-test-workspace`、`/var/tmp/zyd-halo-sandbox` 均位于 `ext4`（硬拒绝 `9p`/`drvfs`/`ntfs`/`cifs`/`vfat`）；
   3. 检查宿主不存在任何 `/mnt/c`、`/mnt/d` 或 `9p`/`drvfs` 挂载；
   4. 检查 `/etc/zyd-halo/trust_root/master_trust_root.json` 存在、`uid=0, gid=0, mode=0444, st_nlink=1, !is_symlink`，且 SHA-256 精确匹配中央登记值；
   5. 检查 `/srv/zyd-halo/ro/executor-v323` 核心运行时模块 SHA-256 精确匹配 `01_QA` 签认的固定 Commit 哈希，且静态扫描零私钥代码；
   6. 检查 `/var/lib/zyd-halo/replay_ledger.json`（若已初始化）单调性相对 `/var/log/zyd-halo-audit/ledger_checkpoints.jsonl` 未发生回退或清空；
   7. 检查目标写入路径与本次工单类别一致（Stage 3 仅允许 `/srv/zyd-halo/controlled-test-workspace`，Stage 7 仅允许本次工单挂载的独立可写交付卷，正式 `ro` 树永不可写）。
