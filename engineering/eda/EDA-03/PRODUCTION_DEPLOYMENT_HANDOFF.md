# ZYD HALO｜HALO EDA Executor v3.2.2 生产可信根最小实施交接 (`PRODUCTION_DEPLOYMENT_HANDOFF.md`)

- **任务编号**：`IC01-R1-E-06`（M03 生产部署最小交接；复用既有 [`TRUST_ROOT_DEPLOYMENT_GUIDE.md`](TRUST_ROOT_DEPLOYMENT_GUIDE.md) 与 [`TRUST_MODEL_AND_BOUNDARY.md`](TRUST_MODEL_AND_BOUNDARY.md)，不重写全量安全架构）
- **候选版本**：`HALO EDA Executor v3.2.2`（分支 `agent/eda-03`，Open PR `#13`）
- **当前部署与准入裁定**：
  - **`DEPLOYMENT_STATUS`**：**`BLOCKED`**（`V321-DEPLOY-01`：生产可信根 `/etc/zyd-halo/trust_root/master_trust_root.json` 及 OS 身份/只读挂载边界未由独立管理员部署）
  - **`QA_ADMISSION_STATUS`**：**`BLOCKED`**（`qa_admission_self_signed = false`；生产可信根未部署且待 `01_QA` 独立复验签认，禁止以隔离测试通过代替生产准入）
- **红线约束**：`06_EDA` 未经负责人授权不得自行生成生产私钥、部署生产可信根、修改生产系统权限或签发生产授权。

---

## 1. 当前真实宿主环境只读诊断

依据只读诊断快照 [`evidence/HOST_READONLY_DIAGNOSIS.json`](evidence/HOST_READONLY_DIAGNOSIS.json)（在当前宿主 WSL2 与原生 Windows 环境仅执行 `stat`/`/proc/mounts`/`id`/版本查询，零写入、零提权）：

| 诊断维度 | 当前真实观测值 | 安全含义 |
| :--- | :--- | :--- |
| **执行平台** | `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.39`（宿主 Windows NTFS） | 具备原生 POSIX `ext4` 与挂载 DrvFs `9p` 双环境 |
| **当前执行账号** | `uid=1000 (zyd)`，所属组含 **`sudo`**, `adm`, `plugdev`, `zyd` | **不满足最小权限**：当前账号具备 `sudo` 且为工作区属主 |
| **关键工具版本** | `kicad-cli 9.0.9`、`Python 3.12.3`、`cryptography 41.0.7`、`OpenSSL 3.0.13`、`git 2.43.0` | 工具链完整，可原生运行全部验签与 KiCad 9 门禁 |
| **根/临时文件系统** | `/` 与 `/tmp`：`ext4` (`/dev/sdd`)，`/tmp` `0:0 01777` | 原生 POSIX 语义，可承载 `/etc/zyd-halo` 与 `/var/lib/zyd-halo` |
| **仓库挂载点** | `/mnt/c`、`/mnt/d`：`9p` (`rw,noatime,aname=drvfs;path=D:\;uid=1000;gid=1000;...`)，`mode=0o777`，`writable_by_cur_uid=true` | 属大小写不敏感 DrvFs，非只读挂载，且被执行器硬拒绝承载生产信任根 (`PRODUCTION_TRUST_ROOT_UNSUPPORTED_FS`) |
| **生产信任根路径** | `/etc/zyd-halo`、`.../trust_root`、`.../master_trust_root.json`：**全部不存在** (`exists: false`) | 默认正式模式按设计 fail-closed 返回 **`rc=3`** (`PRODUCTION_TRUST_ROOT_UNDEPLOYED`) |
| **持久化抗重放账本** | `/var/lib/zyd-halo`、`/var/lib/zyd-halo/replay_ledger.json`：**全部不存在** (`exists: false`) | 尚未配置独立执行器专有可写账本目录 |

---

## 2. 既有部署方案与当前真实环境的差异矩阵

对照既有 [`TRUST_ROOT_DEPLOYMENT_GUIDE.md`](TRUST_ROOT_DEPLOYMENT_GUIDE.md) 与当前宿主现状，存在 5 项实证阻塞差异：

| 差异编号 | 既有方案要求 (`TRUST_ROOT_DEPLOYMENT_GUIDE.md`) | 当前真实环境状态 | 缺失责任方 | 对生产准入影响 |
| :--- | :--- | :--- | :--- | :--- |
| **GAP-01** | `00_MASTER` 离线生成生产 Ed25519 密钥对（私钥脱离 `06_EDA`/Git/ZIP），并在 `main` 锁文件登记公钥指纹 | 尚未生成离线生产主密钥及 `main` 公钥指纹锚点 | `00_MASTER` / 负责人 | 阻塞信任根签发 |
| **GAP-02** | `root` 在原生 POSIX `ext4` 部署 `/etc/zyd-halo/trust_root/master_trust_root.json`（`root:root`、`0444`、非符号/硬链接） | `/etc/zyd-halo` 目录与文件完全缺失（默认正式模式 `rc=3`） | 独立 `INFRA` / `root` | **`DEPLOYMENT_STATUS = BLOCKED`** |
| **GAP-03** | 非特权专用执行账号（如 `halo_exec`，无 `sudo`）运行执行器，对信任根仅只读（`os.access(..., W_OK) == False`） | 当前账号 `zyd (uid=1000)` 属于 `sudo` 组且拥有整个仓库写权限 | 独立 `INFRA` | OS 身份边界未建立 |
| **GAP-04** | 正式硬件基线（`engineering/master_r5_r6_r3/`、`contracts/`）与执行器源码目录在正式运行环境中以只读方式挂载（原生 POSIX，非 `/mnt/*` `0777` DrvFs） | 仓库当前位于 `/mnt/d` DrvFs `9p`（`rw,uid=1000,mode=0777`），同一 UID 理论上可直接绕过 Python 写文件 | 独立 `INFRA` | 正式工程 OS 只读边界未建立 |
| **GAP-05** | 原生 POSIX 持久化抗重放账本目录 `/var/lib/zyd-halo/`（仅执行器专用 UID `0700` 可写，支持 `fcntl.flock`） | `/var/lib/zyd-halo/` 不存在 | 独立 `INFRA` | 正式防重放持久化未就绪 |

---

## 3. 独立 INFRA 实施前置条件与最小操作清单

### 3.1 实施前置条件（缺一不可）
1. **负责人书面授权**：批准进入生产可信根部署窗口，并确认 `01_QA` 已在隔离环境下核验 `HALO EDA Executor v3.2.2` 代码闭环。
2. **固定代码基线**：生产部署节点仅拉取经 `01_QA` 复验通过的固定 Git Commit（禁止在生产节点运行未锁定的开发分支）。
3. **离线主密钥就绪**：`00_MASTER` 已在脱离 `06_EDA` 与 CI 执行节点的离线/HSM 环境完成生产 Ed25519 密钥对生成，并交付**仅含公钥**的 `master_trust_root.json`（`schema: "halo_trust_root_v2"`、`root_purpose: "PRODUCTION_MASTER_TRUST_ROOT"`、`deployment_status: "DEPLOYED"`、`production_allowed: true`、`key_id` 不得以 `TEST` 开头）及其带外 SHA-256 指纹。
4. **独立目标主机/容器**：具备原生 POSIX `ext4`（或受控只读根镜像 + 持久化 `ext4` 卷）及 `KiCad 9.0.9`、`Python 3.12+`、`cryptography >= 41.0`。

### 3.2 最小可执行操作清单（由独立 INFRA 以 `root` 执行，`06_EDA` 禁止代执）

```bash
# Step 1: 创建专用无 sudo、无登录 Shell 的执行器账号与组
sudo groupadd --system halo_exec
sudo useradd --system --gid halo_exec --home-dir /nonexistent --shell /usr/sbin/nologin halo_exec

# Step 2: 确认 /etc 与 /var/lib 位于原生 POSIX 文件系统（禁止 9p/drvfs/ntfs/cifs）
findmnt -no FSTYPE,OPTIONS -T /etc
findmnt -no FSTYPE,OPTIONS -T /var/lib

# Step 3: 安装生产可信根（仅含 00_MASTER 公钥；root:root 0755/0444，非符号/硬链接）
sudo install -d -m 0755 -o root -g root /etc/zyd-halo /etc/zyd-halo/trust_root
sudo install -m 0444 -o root -g root /secure/intake/master_trust_root.json \
  /etc/zyd-halo/trust_root/master_trust_root.json

# Step 4: 创建持久化抗重放账本目录与受控隔离工作目录（原生 ext4）
sudo install -d -m 0700 -o halo_exec -g halo_exec /var/lib/zyd-halo
sudo install -d -m 0700 -o halo_exec -g halo_exec /var/tmp/zyd-halo-sandbox

# Step 5: 将固定 Commit 的执行器源码与只读正式基线树以只读方式挂载/授权给 halo_exec
# 示例（Linux bind mount；容器场景使用 --mount readonly）：
# sudo mount --bind -o ro /srv/zyd-halo/repo-pinned /srv/zyd-halo/ro-view
# sudo mount -o remount,ro,bind /srv/zyd-halo/ro-view
# （对授权产出的目标交付目录按单次受控发布工单挂载独立可写目标卷，不直接挂载正式主仓为可写）

# Step 6: 静态属性核验并回传 01_QA 与中央管理 main 归档
stat -c "%u:%g %a links=%h type=%F %n" /etc/zyd-halo /etc/zyd-halo/trust_root \
  /etc/zyd-halo/trust_root/master_trust_root.json /var/lib/zyd-halo
sha256sum /etc/zyd-halo/trust_root/master_trust_root.json
sudo -u halo_exec test ! -w /etc/zyd-halo/trust_root/master_trust_root.json && echo "RO_TRUST_ROOT_OK"
```

---

## 4. 中央签发、撤销、回滚与四层权限边界

### 4.1 中央签发、密钥轮换与紧急撤销
- **离线三件套签发（`00_MASTER`）**：
  1. 在只读基线运行 `halo_patch_engine_v3.py freeze-manifest --target <pcb> --out <draft.json>` 获取未签名目标哈希草稿；
  2. 离线使用 `00_MASTER` Ed25519 私钥按域 `ZYD-HALO-V320-TARGET-MANIFEST-V1` 签署 `target_manifest`；
  3. 离线按目标工程 SHA、允许操作、允许网络/对象 UUID、唯一 `nonce` 与有效时间窗编制并按域 `ZYD-HALO-V320-AUTH-GRANT-V1` 签署 `halo_master_authorization_v2`；
  4. 离线锚定 `target_manifest_sha256`、`auth_manifest_sha256` 与 `nonce`，按域 `ZYD-HALO-V320-TRUSTED-BASELINE-V1` 签署 `halo_master_trusted_baseline_v2`。
- **密钥轮换**：向 `master_trust_root.json` 的 `keys` 追加新生产 `key_id`，经 `01_QA` 核验指纹后由 `INFRA` 原子替换部署（旧密钥自然过期后移除）。
- **紧急撤销**：将作废或疑似泄露的 `key_id` 写入 `revoked_key_ids` 并由 `INFRA` 以 `install -m 0444 -o root -g root` 原子更新 `/etc/zyd-halo/trust_root/master_trust_root.json`；执行器在验签前即返回 `*_REVOKED_SIGNING_KEY_ID`（`rc=1`）。
- **部署回滚**：保留上一已签认的 `master_trust_root.json` 离线归档副本；若新信任根配置异常，由 `INFRA` 原子恢复上一已核验版本（`0444 root:root`）或直接移除文件使执行器立即退回 fail-closed `rc=3`（拒绝全部生产写入），同时保留 `/var/lib/zyd-halo/replay_ledger.json`（**严禁清空抗重放账本**，防止历史授权被重放）。

### 4.2 四层权限边界显式区分（不得混为一谈）

| 安全边界层级 | 实施机制与责任方 | 防护对象 | 明确局限性（不可替代关系） |
| :--- | :--- | :--- | :--- |
| **L1：Python 应用层保护** | `06_EDA`（`halo_trust_core.py` v3.2.2：Ed25519 仅验签、跨 FS 路径/保护文件名拦截、`StageTransactionContext`、WAL/`dir_fd`/`O_NOFOLLOW` 原子事务） | 防止经由任何 HALO CLI/Python API 入口的未授权、伪造、越界、符号/硬链接与大小写绕过写入 | 运行于用户态 Python 进程内；**无法阻止**同 OS UID 进程直接调用 `open()` 或原始 `pcbnew.SaveBoard()` |
| **L2：独立 OS 身份隔离** | 独立 `INFRA`（专用无 `sudo` 账号 `halo_exec` + 独立属主/ACL） | 防止执行器进程篡改 `/etc/zyd-halo/trust_root/`、修改自身源码或提权访问其他窗口工作区 | 需配合只读挂载限制正式工程目录的写入权限 |
| **L3：正式工程只读挂载保护** | 独立 `INFRA`（内核级 `mount -o ro,bind` / 只读卷挂载正式 `engineering/master_r5_r6_r3/`、`contracts/` 与执行器源码树） | 从操作系统内核层保证即使出现未知应用缺陷，正式基线与契约仍为只读不可写 | 不负责鉴别某次授权是否来自真实 `00_MASTER` 或是否被重放 |
| **L4：生产可信根离线签发与部署** | `00_MASTER`（离线私钥）+ `INFRA`（`root` 固定原生 POSIX 部署）+ `01_QA`（带外指纹核验） | 建立不可伪造的密码学授权来源、抗重放与吊销语义 | 必须建立在 L1+L2+L3 之上，缺任一层均不得宣称生产准入 |

---

## 5. `01_QA` 独立验证入口与明确通过判据

### 5.1 隔离代码复验入口（当前即可执行，不依赖生产部署）
```bash
# 1. 完整性与零私钥静态核查
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
cd ../../..
grep -rnE "Ed25519PrivateKey|\.sign\(|private_bytes" \
  engineering/eda/EDA-03/tools/ engineering/eda/tools/ engineering/eda/EDA-02/scripts/

# 2. WSL2 原生 KiCad 9.0.9 全量 52 项测试（22历史 + 19安全/事务 + 7路径/API + 4 v3.2.2 API/ext4/DrvFs）
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py

# 3. 原生 Windows NTFS 跨平台测试（必须在 Windows PowerShell / CMD 运行，禁止 POSIX 替代）
python engineering\eda\EDA-03\tests\test_v322_windows_ntfs_security.py
```

### 5.2 生产部署就绪复验入口（须在独立 INFRA 完成第 3 节清单后，以 `halo_exec` 账号执行）
1. **文件与权限核验**：确认 `/etc/zyd-halo/trust_root/master_trust_root.json` 位于原生 POSIX（非 `9p`/`drvfs`/`ntfs`），`uid=0, gid=0, mode=0444, st_nlink=1, !is_symlink`，且 SHA-256 与中央 `main` 锁文件及 `00_MASTER` 带外指纹一致。
2. **账号与挂载核验**：以 `halo_exec` 验证对 `/etc/zyd-halo/trust_root/master_trust_root.json`、执行器源码与正式基线挂载点写入返回 `EACCES`/`EROFS`；对 `/var/lib/zyd-halo/` 可读写加锁。
3. **正式模式端到端正负向验收（不使用 `--isolated-test-mode`）**：
   - 未签名 / 篡改 / 未知密钥 / 吊销密钥 / `TEST-ISOLATED-*` 密钥 / 环境变量替换 `HALO_TRUST_ROOT` -> 全部拒绝（`rc=1`），目标零字节变化；
   - `00_MASTER` 离线签发的合法隔离靶标工单 -> 首次执行 `rc=0`，原样重放立即拒绝 `rc=1` (`AUTH_REPLAY_DETECTED`)。

### 5.3 明确四轴通过判据

| 状态轴 | `PASS` 判据 | `REWORK` 判据 | `BLOCKED` 判据 |
| :--- | :--- | :--- | :--- |
| **`CODE_STATUS`** | `V321-API-01`、`V321-FS-01` 及全部历史安全缺陷在固定 Commit 代码闭环，运行时零私钥代码，无仓内越界修改 | 任一写入入口或文件系统边界仍存在可复现绕过 | — |
| **`ISOLATED_TEST_STATUS`** | 全部 54 项隔离原生测试（WSL2 `52/52` + Native Windows NTFS `2/2`）`rc=0`，目标前后 SHA-256 实证吻合 | 任一测试用例失败或存在退化 | Windows/DrvFs 宿主不可用导致跨平台证据缺失 |
| **`DEPLOYMENT_STATUS`** | L2+L3+L4 全部由独立 `INFRA` / `00_MASTER` 实施并通过第 5.2 节实证验收 | 部署属性违规（如权限过宽、DrvFs 挂载或公钥指纹不匹配） | `/etc/zyd-halo/trust_root/master_trust_root.json` 未部署或 OS 身份/只读边界未建立（**当前状态**） |
| **`QA_ADMISSION_STATUS`** | `CODE_STATUS=PASS`、`ISOLATED_TEST_STATUS=PASS`、`DEPLOYMENT_STATUS=PASS` 且 `01_QA` 独立签发 `QA_ADMISSION.json` | 代码或隔离测试存在未闭环缺陷 | 生产部署未完成或 `01_QA` 尚未独立签认（**当前状态**） |
