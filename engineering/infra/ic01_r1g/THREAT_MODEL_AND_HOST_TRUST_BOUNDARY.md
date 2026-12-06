# ZYD HALO｜IC01-R1-G-INFRA 现实威胁模型与宿主信任边界 (`THREAT_MODEL_AND_HOST_TRUST_BOUNDARY.md`)

- **任务编号**：`IC01-R1-G-INFRA`（独立宿主安全隔离方案研究与只读预检；**非生产部署**）
- **执行窗口**：`ZYD-HALO-INFRA`（写入分支 `agent/infra-r1f`，目录 `engineering/infra/ic01_r1g/`）
- **固定前置基线**：中央规划 `416883f0c920d648fd0afc3ff4f391437473041a`、R1-F 中央验收 `d22129ca7142799cec3e318adcb7e4975ddd4ba1`、R1-F INFRA 证据 `7aa00eecc97f924b110226147537ca43a38f3897`
- **状态声明**：`DEPLOYMENT_STATUS = BLOCKED`、`QA_ADMISSION_STATUS = BLOCKED`、`FORMAL_ROUTING_AUTHORIZED = false`

---

## 1. 核心安全公理：宿主管理员信任边界（TCB 不可倒置原则）

> **强制声明**：操作系统内部权限隔离（UID/GID、`ro,bind`、mount namespace、seccomp/AppArmor）**只能约束低特权客体进程（如 `halo_exec`），绝不能对抗不可信的宿主管理员或 Hypervisor 控制面**。
> 若 Windows 宿主管理员、Hypervisor 管理员或宿主机 `root` 本身不可信，或与不可信在线 Agent 共享同一提权/管理通道（例如同一 Windows 会话可直接执行 `wsl -u root`），则 **WSL2 内部任何权限配置都不足以构成生产安全隔离**。

因此，ZYD HALO 生产执行环境必须严格分离 **四类互不重合的权责主体** 与 **两道不可替代的防线**：

1. **宿主信任计算基（Host TCB，由受信独立管理员 `INDEPENDENT_INFRA` 维护）**：
   - 保证 OS 内核、`root` 凭据、只读挂载配置、`/etc/zyd-halo/trust_root/master_trust_root.json` 完整性及 `/var/lib/zyd-halo/replay_ledger.json` 抗删除审计链不被执行器或在线 Agent 破坏。
   - **前提**：`INDEPENDENT_INFRA` 管理员必须是独立于所有在线开发/EDA Agent 窗口的受信人工或受控运维身份，拥有独立 OS 管理凭据。
2. **密码学签名权责分离（L4 离线信任根，由负责人 / `00_MASTER` 离线控制 + `01_QA` 带外核验）**：
   - 即使受信宿主管理员（或云厂商 Hypervisor）发生妥协，由于 Ed25519 生产签名私钥**永不进入生产执行宿主、Git 或任何在线 Agent 环境**，攻击者仍**无法伪造合法的 `00_MASTER` 离线签名工单**（仅能拒绝服务或篡改本机校验代码，而后者会被 `01_QA` 独立复验与只读基线哈希核查捕获）。

---

## 2. 针对 R1-F 实证缺陷的现实威胁模型（T1–T6）

基于 `7aa00eecc97f924b110226147537ca43a38f3897` 与本轮非侵入只读预检的实证观测，生产环境面临 6 类现实威胁：

| 威胁编号 | 攻击面 / 失效场景 | 当前 Windows 11 + WSL2 工作站实证现状 | 后果 | 必需缓解边界 |
| :--- | :--- | :--- | :--- | :--- |
| **`T1`** | **执行器进程越权（`halo_exec` 应用缺陷或 RCE）** | R1-F 已在 WSL2 内核层证实 `halo_exec`（`uid=999`, 无 `sudo`, `/usr/sbin/nologin`）对 `/etc/zyd-halo/trust_root` 返回 `EACCES`，对 `ro,bind` 返回 `EROFS` | 若无 L2/L3，应用漏洞可直接篡改信任根、执行器源码或正式 PCB | L2 非特权账号 + L3 内核 `ro,bind,nosuid,nodev` + 只读宿主 |
| **`T2`** | **同 Windows 会话跨窗口 `wsl -u root` 逃逸（`INFRA-BLK-02` 核心）** | 本机所有本地 Agent 窗口运行于同一非提权 Windows 会话，任意同会话进程均可**无密码执行 `wsl -d Ubuntu-24.04 -u root`**，瞬间获取 WSL2 `uid=0` | 同机任一 Agent 可直接改写 `/etc/zyd-halo/trust_root/master_trust_root.json`、卸载 `ro,bind`、替换执行器代码、清空 `/var/lib/zyd-halo/replay_ledger.json` 或伪造验证日志 | **必须物理/OS 级移除同会话 `wsl -u root` 控制面**：采用独立管理原生 Linux 宿主（推荐）或 VHDX/管理权限严格受独立 Windows Admin 隔离的独立 VM（绝不以 WSL2 充当生产宿主） |
| **`T3`** | **WSL2 9p DrvFs `0777` 侧信道写入（`INFRA-BLK-02`）** | 本轮只读预检再次证实 `/mnt/c`、`/mnt/d` 挂载为 `9p rw,aname=drvfs;uid=1000;gid=1000`，默认目录权限 `0777`，`halo_exec` 在默认 WSL2 命名空间对 `/mnt/d` 具备 `W_OK=True` | 即使 `/srv/zyd-halo/ro/formal-baseline` 只读，被攻破的 `halo_exec` 仍可直接绕道 `/mnt/d/...` 篡改 Windows 侧仓库工作树或其他窗口工件 | **完全消除 DrvFs / 宿主机共享目录**：生产执行宿主不挂载 Windows 磁盘、不启用共享文件夹（No DrvFs / No Enhanced Session / No Shared Folders） |
| **`T4`** | **宿主/WSL 重启后只读挂载失效与账本丢失/篡改（`INFRA-BLK-02`）** | R1-F 使用运行时 `mount --bind && mount -o remount,ro,bind`，在 `wsl --shutdown` 或 Windows 更新重启后不自动恢复；未配置启动后挂载校验门禁与独立只追加账本检查点 | 重启后 `/srv/zyd-halo/ro/*` 可能退化为空目录或回落至可写父目录；或历史已消费 nonce 账本被静默清空导致旧授权重放 | 原生 `systemd` `.mount` 持久化单元（`ro,bind,nosuid,nodev`）+ 执行前 fail-closed 挂载与哈希守卫 + `ext4` 持久账本 + `root` 只追加（`chattr +a`）检查点镜像 |
| **`T5`** | **宿主管理员不可信 / 凭据混用 / 生产私钥在线泄露** | 当前 `owner_offline_key = NOT_VERIFIED_READY`，尚未建立独立管理员 SSH/登录凭据与离线签名隔离链路 | 若管理员凭据与在线 Agent 共用，或私钥曾落盘在线主机/Git/ZIP，则 L4 密码学边界彻底失效 | 明确受信管理员权责矩阵；仅负责人离线/HSM 环境持有 Ed25519 私钥；`01_QA` 带外核验指纹 + 中央 `main` 公开登记后方可安装公钥 |
| **`T6`** | **测试凭证与正式目标混用 / 阶段准入循环依赖（`INFRA-BLK-03`）** | 固定 EDA v3.2.2（`215e90f8`）缺少签名 `target_class`、`TEST-CAP-*`/`SNAP1-FORMAL-*` 命名空间绑定及分拆 QA 凭证保护 | 测试快照可能被冒充正式 SNAP-1，或测试授权被重放至正式工程 | `06_EDA` v3.2.3 代码修复 + `01_QA` 独立代码复验 + 独立 `INFRA` 路径与只读挂载分离 + 连续账本不清空 |

---

## 3. 角色与信任边界责任矩阵（Separation of Duties）

| 角色 | 运行位置 | 持有权限 / 资产 | 明确禁止事项 | 信任假设（TCB 说明） |
| :--- | :--- | :--- | :--- | :--- |
| **负责人 / `00_MASTER`（离线签发）** | 离线 / 气隙环境或硬件 HSM | Ed25519 生产签名私钥（唯一持有者）、正式/受控测试目标清单与授权工单签发权 | 严禁将私钥放入在线工作站、生产执行宿主、Git、ZIP 或日志 | **L4 密码学最高信任根** |
| **`INDEPENDENT_INFRA`（受信宿主管理员）** | 独立生产 Linux 宿主（或独立管理 VM）`infra_admin` 身份 | 独立 OS `root`/`sudo` 凭据、持久化 `ro,bind` 挂载配置、`/etc/zyd-halo/trust_root/master_trust_root.json` 安装权、只追加审计检查点管理权 | 严禁生成/读取生产私钥、修改 EDA 源码、清空/重置 `/var/lib/zyd-halo/replay_ledger.json`、代签 `01_QA` 准入或启动正式布线 | **Host TCB 受信主体**；其误操作或恶意行为通过 L4 离线签名 + `01_QA` 独立审计 + 只追加校验链实现可检测与权限最小化 |
| **`halo_exec`（生产执行账号）** | 独立生产宿主本地非特权系统账号（`nologin`, 无 `sudo`, 无 SSH） | 仅对 `/var/lib/zyd-halo`、`/var/tmp/zyd-halo-sandbox`、`/srv/zyd-halo/controlled-test-workspace`（及经授权单次目标卷）可写 | 无 `sudo`、无网络监听、无宿主磁盘/DrvFs 访问、对信任根与只读挂载树零写权限 | **非受信执行沙箱主体**（假设可能存在未知应用漏洞） |
| **`01_QA`（独立验收与带外核验方）** | 独立只读审计账号 `qa_auditor` + 离线带外核验通道 | 独立公钥指纹带外核验权、生产正负向及重启/回滚验收权、`QA_PLATFORM_CAPABILITY_ADMISSION.json` 与 `QA_FORMAL_TARGET_CLEARANCE.json` 唯一签发权 | 不持有生产签名私钥、不具备宿主 `root` 写权限（生产部署由 INFRA 执行，QA 独立只读核验并触发受控测试） | **独立验证见证方** |
| **`06_EDA`（执行器研发窗口）** | 独立开发工作区（`agent/eda-03`） | 仅在仓库分支开发候选源码与隔离测试 | 不具备生产宿主登录权、不安装信任根、不接触正式基线写权限、不自签生产准入 | **非生产运维主体** |

---

## 4. 关键否定结论（防止边界误判）

1. **禁止将“WSL2 内部强化（`unshare -m` / `systemd` / `halo_exec`）”等同于独立生产宿主**：只要本机非提权 Windows 会话仍可执行 `wsl -u root`，WSL2 内部权限即无法防御同会话进程提权（`T2`）。
2. **禁止在 WSL2 内部运行嵌套 KVM/QEMU 作为“独立 VM”**：本轮预检虽观测到 WSL2 内存在 `/dev/kvm` 与 `vmx` 标志，但嵌套 VM 仍运行于 WSL2 客体内核之下，宿主同一 Windows 会话仍可通过 `wsl -u root` 接管嵌套 VM 进程与磁盘镜像，**不能解决 `T2`**。
3. **禁止在宿主管理员不可信前提下宣称隔离成立**：无论是原生 Linux、云 VPS 还是本地 Hyper-V VM，都必须在部署审批单中显式登记唯一受信宿主管理员身份及其凭据隔离方式。
