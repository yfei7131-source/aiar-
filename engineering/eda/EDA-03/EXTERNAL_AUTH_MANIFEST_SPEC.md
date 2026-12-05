# ZYD HALO EDA-03 — 外部目标哈希清单与外部拆线授权清单规范 (`v3.1.1`)

**适用版本**：`HALO EDA Executor v3.1.1`（`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py`）  
**关闭缺陷**：`P0-01 / V3-DEF-02`（目标哈希清单强制输入，杜绝条件绕过）、`P0-02 / V3-DEF-01B`（外部独立 MASTER 拆线授权 + 可信基线绑定，杜绝补丁自签 `approval_id` 伪造）  
**治理声明**：`06_EDA` 仅负责执行器修复、规范编写及本地验证，**严禁自我签认安全准入**（`qa_admission_self_signed = false`）；独立安全准入仅由 `01_QA` 签发，正式拆线授权仅由 `00_MASTER` 签发。

---

## 1. 信任链与零绕过架构（Zero-Bypass Trust Chain）

`HALO EDA Executor v3.1.1` 在正式 `apply` 阶段建立两条不可绕过的外部信任链：

```mermaid
flowchart LR
  M["00_MASTER 基线冻结输入"] --> TM["--target-manifest\n(halo_target_manifest_v1)"]
  M --> TB["--trusted-baseline\n(halo_master_trusted_baseline_v1)"]
  TB -->|"SHA-256 精确锚定 auth_manifest_sha256"| AM["--auth-manifest\n(halo_master_ripup_authorization_v1)"]
  TM -->|"10+ 项工程字节/网表/规则/受保护库强制核验"| E["halo_patch_engine_v3.py v3.1.1\nformal apply (8-Gate Atomic)"]
  AM -->|"仅在存在拆线请求时核验\nUUID + 几何 + 有效期 + 网络/操作范围"| E
  P["--patch\n(halo_eda_patch_v3 / v2)\n补丁内 approval_id 永不采信"] --> E
  E -->|"全部门禁通过 -> 原子 os.replace 提交"| OUT["输出 PCB"]
  E -->|"任意拒绝/失败/异常 -> 零字节变更回滚"| RB["目标 & 输出字节 100% 不变"]
```

### 1.1 全部入口统一封口（Zero Alternative-CLI Bypass）

仓库 `engineering/eda/` 内所有补丁应用与布线执行入口已全部收敛至 `halo_patch_engine_v3.py v3.1.1`：

| 入口脚本 | CLI 子命令 / 函数 | P0-01 外部目标清单 | P0-02 外部授权 + 可信基线 | `--no-drc` 绕过 |
| :--- | :--- | :--- | :--- | :--- |
| `engineering/eda/EDA-03/tools/halo_patch_engine_v3.py` | `apply` / `apply_patch_v3()` | **必填**（`--target-manifest` / `--manifest`） | 拆线**必填**（`--auth-manifest` + `--trusted-baseline`） | 不存在 |
| `engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py` | `apply` / `apply_patch_v2()` | 100% 透传至 `v3.1.1`（**必填**） | 100% 透传至 `v3.1.1`（拆线**必填**） | 不存在 |
| `engineering/eda/tools/patch_engine.py` | `apply` / `apply_patch()` | 100% 委派至 `v3.1.1`（**必填**） | 100% 委派至 `v3.1.1`（拆线**必填**） | **已移除**（API `verify_drc=False` 返回 `DRC_BYPASS_PROHIBITED`） |
| `engineering/eda/tools/halo_eda_exec.py` | `apply-patch` | 100% 委派至 `v3.1.1`（**必填**） | 100% 委派至 `v3.1.1`（拆线**必填**） | **已移除** |
| `engineering/eda/EDA-03/tools/halo_v3_sipi_router.py` | CLI / `run_halo_v3_sipi()` | 启动前即调用 `validate_target_manifest_strict()`（**必填**） | 拆线经 `verify_external_ripup_authorization()` 核验（**必填**） | 不存在 |

---

## 2. P0-01 规范：外部目标哈希清单 (`halo_target_manifest_v1`)

### 2.1 强制要求

1. 正式 `apply` 必须通过独立的外部文件提供 `--target-manifest <path>`（别名 `--manifest`），且**不得**与 `--patch` 为同一文件（拒绝 `SELF_REFERENTIAL_TARGET_MANIFEST`）。
2. 无任何默认值、无 `if expected_manifest:` 条件跳过、无 `--dry-run` 跳过、无 legacy `v2` 跳过、无异常回退跳过。
3. 所有必需 SHA-256 字段必须严格匹配 `^[0-9a-f]{64}$`（禁止占位符、空字符串、`null` 或短哈希）。
4. 对 `halo_eda_patch_v3` 补丁，执行器同时强制核验：
   - 外部 `--target-manifest` vs 实际磁盘工程字节（PCB/SCH/PRO/DRU/网表/受保护库/规则）；
   - 补丁内置 `target_manifest` vs 实际磁盘工程字节及外部清单 `snapshot_version`；
   - 补丁 `base_pcb_sha256` vs 外部清单 `target_pcb_sha256`。
5. 任意检查失败在触碰目标文件或输出文件前立即拒绝，返回非零退出码（`1`；缺失原理图返回 `3`），目标工程与已存在输出文件字节 **100% 零变化**。

### 2.2 必填字段定义

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `manifest_schema` | `string` | 必须为 `"halo_target_manifest_v1"` |
| `manifest_version` | `string` | 必须为 `"1.0.0"` 或 `"3.1.1"` |
| `snapshot_version` | `string` | 非空快照版本标识（如 `"SNAP-1"`、`"PRE-SNAP-TEST"`） |
| `target_pcb_sha256` | `hex64` | 目标 `.kicad_pcb` 字节 SHA-256 |
| `target_sch_sha256` | `hex64` | 同名 `.kicad_sch` 字节 SHA-256 |
| `target_pro_sha256` | `hex64` | 同名 `.kicad_pro` 字节 SHA-256 |
| `target_dru_sha256` | `hex64` | 同名 `.kicad_dru` 字节 SHA-256 |
| `pad_net_map_sha256` | `hex64` | 全板焊盘坐标与网络映射规范摘要 |
| `qa_canonical_netlist_sha256` | `hex64` | 与 `01_QA` `patch_admission.py:compute_canonical_netlist_sha256()` 逐比特一致的规范网表摘要 |
| `fp_lib_table_sha256` | `hex64` | 工程目录 `fp-lib-table` 字节 SHA-256 |
| `footprint_libs_digest` | `hex64` | 受保护 `footprints/` 目录树确定性递归摘要 |
| `sym_lib_table_sha256` / `symbol_libs_digest` | `hex64` | 目标工程包含符号库表或 `symbols/` 目录时必填 |
| `process_manifest_sha256` | `hex64` | 绑定 `05_SCM` 工艺矩阵文件时必填 |
| `footprint_count` | `int > 0` | 目标板封装总数 |
| `process_stackup_manifest` | `object` | 必须包含全部 11 项叠层与 DRU 最小规则约束字段 |
| `qa_admission_target_hashes` | `object` | 必须与上述全部 SHA 字段内部完全一致（杜绝分裂哈希） |

### 2.3 P0-01 拒绝码清单

| 拒绝码 (`failure_code`) | 退出码 | 触发场景 |
| :--- | :---: | :--- |
| `MISSING_TARGET_MANIFEST` / argparse rc=`2` | `1` / `2` | 未提供 `--target-manifest` 或 Python API 传入 `None` |
| `TARGET_MANIFEST_NOT_FOUND` | `1` | 清单文件路径不存在 |
| `SELF_REFERENTIAL_TARGET_MANIFEST` | `1` | `--target-manifest` 与 `--patch` 指向同一文件 |
| `EMPTY_TARGET_MANIFEST` / `MISSING_OR_EMPTY_EXTERNAL_TARGET_MANIFEST` | `1` | 空白文件或空 JSON `{}` |
| `INVALID_TARGET_MANIFEST_JSON` | `1` | JSON 语法损坏 |
| `TARGET_MANIFEST_VERSION_MISMATCH` | `1` | `manifest_schema` / `manifest_version` 不支持，或补丁与外部清单 `snapshot_version` 不一致 |
| `INCOMPLETE_TARGET_MANIFEST` | `1` | 缺失任一必填字段、`snapshot_version`、`footprint_count`、`process_stackup_manifest` 键或内部哈希分裂 |
| `INVALID_TARGET_MANIFEST_SHA` | `1` | 任一 SHA 字段不符合 64 位小写十六进制格式 |
| `TARGET_PCB_SHA256_MISMATCH` | `1` | 目标 `.kicad_pcb` 字节被篡改或版本错配 |
| `TARGET_MANIFEST_MISMATCH` | `1` | SCH / PRO / DRU / 网表 / 焊盘映射 / `fp-lib-table` / `footprints/` / `symbols/` / 规则任一项与实际工程不符 |
| `PATCH_MISSING_OR_EMPTY_PATCH_TARGET_MANIFEST` | `1` | `halo_eda_patch_v3` 补丁删除或清空内置 `target_manifest`（阻断 `QA-V3-ADV-02`） |
| `MISSING_SCHEMATIC_PARITY_BLOCKED` | `3` | 同名 `.kicad_sch` 缺失，无法执行 `--schematic-parity` |

---

## 3. P0-02 规范：外部独立拆线授权清单与可信基线

### 3.1 核心安全原则

1. **补丁内部 `approval_id` 零信任**：补丁 JSON 中的任何 `authorized_ripup_whitelist.approval_id`、`approved_by` 字段在正式 `apply` 中**完全不作为授权依据**。
2. **双文件独立绑定**：当补丁包含任何现有锁铜移除请求（`removed_whitelisted_tracks` / `removed_whitelisted_vias` / `removed_whitelisted_arcs`）时，必须同时传入：
   - `--auth-manifest <path>`（别名 `--whitelist`）：`00_MASTER` 签发的独立拆线授权清单（`halo_master_ripup_authorization_v1`）；
   - `--trusted-baseline <path>`：`00_MASTER` 维护的独立可信基线锚点（`halo_master_trusted_baseline_v1`），精确锁定 `auth_manifest_sha256`、`approval_id`、`approved_by == "00_MASTER"`、`snapshot_version`、`target_pcb_sha256` 与 `target_manifest_sha256`。
3. **禁止自签与自指**：
   - 执行器不提供任何“生成/签署拆线授权清单”或“生成可信基线”的 CLI 命令或工具函数；
   - `--auth-manifest`、`--trusted-baseline`、`--patch`、`--target-manifest` 必须为两两不同的独立文件；
   - `owner_window`、`issuer_window`、`approved_by` 均必须严格等于 `"00_MASTER"`（`06_EDA` 或任何其他窗口签发均拒绝 `UNTRUSTED_BASELINE_ISSUER` / `UNTRUSTED_OR_UNAPPROVED_AUTH_MANIFEST`）。
4. **严格对象级与时效级绑定**：
   - 授权必须包含有效 UTC 截止时间 `expires_utc`（必须带时区且大于当前 UTC 时间）；
   - 授权必须限定 `allowed_operations`（子集：`["ripup_track", "ripup_via", "ripup_arc"]`）、`allowed_nets` 及 `authorized_objects`；
   - `authorized_objects` 中每一条记录必须同时绑定目标板上**真实存在的 KiCad 对象 UUID (`object_id`)** 与**精确规范几何参数**，且每个 UUID 只能被 1-to-1 消费一次；
   - 铜区（copper zone）删除在正式 `apply` 上无条件禁止（`UNAUTHORIZED_COPPER_ZONE_REMOVAL`）。

### 3.2 `halo_master_ripup_authorization_v1` 字段结构

参考完整模板：[MASTER_RIPUP_AUTH_EXAMPLE.json](file:///d:/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree/engineering/eda/EDA-03/templates/MASTER_RIPUP_AUTH_EXAMPLE.json)

| 字段 | 类型 | 必填 | 校验规则 |
| :--- | :--- | :---: | :--- |
| `schema` | `string` | 是 | `"halo_master_ripup_authorization_v1"` |
| `schema_version` | `string` | 是 | `"1.0.0"` |
| `approval_id` | `string` | 是 | 匹配 `^MASTER-[A-Z0-9][A-Z0-9_-]{3,63}$` 且禁止包含 `NONE/PENDING/UNAPPROVED/FORGED/SELF/AUTO/DUMMY/BYPASS` |
| `status` | `string` | 是 | 实盘生效时必须为 `"APPROVED"`（示例模板刻意使用 `"EXAMPLE_TEMPLATE_NOT_ACTIVE_APPROVAL"` 防止误用） |
| `issuer_window` / `approved_by` | `string` | 是 | 均必须为 `"00_MASTER"` |
| `snapshot_version` | `string` | 是 | 必须与 `--trusted-baseline` 及 `--target-manifest` 完全一致 |
| `expires_utc` | `ISO-8601 UTC` | 是 | 必须含时区后缀且 `expires_utc > now_utc` |
| `target_binding` | `object` | 是 | 绑定 `pcb_sha256`、`sch_sha256`、`netlist_sha256`、`pro_sha256`、`dru_sha256`、`target_manifest_sha256` |
| `allowed_operations` | `list[str]` | 是 | 非空，元素限于 `ripup_track` / `ripup_via` / `ripup_arc` |
| `allowed_nets` | `list[str]` | 是 | 非空，限制允许拆线的网络集合 |
| `max_removed_tracks` / `vias` / `arcs` | `int` | 可选 | 数量上限护栏 |
| `authorized_objects` | `list[obj]` | 是 | 非空，每项必须含 `object_type`（`PCB_TRACK`/`PCB_VIA`/`PCB_ARC`）、真实 KiCad UUID `object_id`、`net` 及精确几何坐标 |

### 3.3 `halo_master_trusted_baseline_v1` 字段结构

参考完整模板：[MASTER_TRUSTED_BASELINE_EXAMPLE.json](file:///d:/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree/engineering/eda/EDA-03/templates/MASTER_TRUSTED_BASELINE_EXAMPLE.json)

| 字段 | 类型 | 必填 | 校验规则 |
| :--- | :--- | :---: | :--- |
| `schema` | `string` | 是 | `"halo_master_trusted_baseline_v1"` |
| `owner_window` | `string` | 是 | 必须为 `"00_MASTER"` |
| `snapshot_version` | `string` | 是 | 必须与授权清单及目标清单一致 |
| `approved_ripup_authorizations` | `list[obj]` | 是 | 非空列表，每项包含 `approval_id`、`approved_by == "00_MASTER"`、`status == "APPROVED"`、`snapshot_version`、`target_pcb_sha256`、`target_manifest_sha256`、`auth_manifest_sha256` |

### 3.4 P0-02 拒绝码清单

| 拒绝码 (`failure_code`) | 退出码 | 触发场景 |
| :--- | :---: | :--- |
| `MISSING_EXTERNAL_AUTH_MANIFEST` | `1` | 补丁请求拆线但未提供外部 `--auth-manifest`（即便补丁内伪造了 `approval_id`） |
| `MISSING_TRUSTED_BASELINE` | `1` | 提供了 `--auth-manifest` 但未提供独立 `--trusted-baseline` |
| `SELF_REFERENTIAL_AUTH_MANIFEST` / `SELF_REFERENTIAL_TRUSTED_BASELINE` | `1` | 授权文件或基线文件与 `--patch` / `--target-manifest` / 彼此重合 |
| `UNTRUSTED_BASELINE_ISSUER` / `UNTRUSTED_OR_UNAPPROVED_AUTH_MANIFEST` | `1` | 签发者或批准者不是 `00_MASTER`，或状态非 `APPROVED` |
| `INVALID_AUTH_APPROVAL_ID` | `1` | `approval_id` 格式无效或包含禁用词（`FORGED`/`SELF`/`PENDING` 等） |
| `AUTH_MANIFEST_EXPIRED` / `MISSING_OR_INVALID_AUTH_EXPIRY` | `1` | 授权已过期或时间格式缺失/无时区 |
| `AUTH_NOT_BOUND_IN_TRUSTED_BASELINE` | `1` | `--auth-manifest` 字节 SHA-256 或 `approval_id` 未登记在 `00_MASTER` 可信基线中 |
| `AUTH_SNAPSHOT_VERSION_MISMATCH` | `1` | 授权、可信基线与目标清单三者 `snapshot_version` 不一致 |
| `TRUSTED_BASELINE_TARGET_PCB_MISMATCH` / `AUTH_TARGET_BINDING_MISMATCH` | `1` | 授权或可信基线绑定的工程 SHA 与实际目标板不匹配 |
| `AUTH_OPERATION_OUT_OF_SCOPE` | `1` | 补丁请求的拆线类型（如 `ripup_via`）超出 `allowed_operations` |
| `AUTH_NET_OUT_OF_SCOPE` | `1` | 补丁请求拆线的网络超出 `allowed_nets` |
| `AUTH_OBJECT_MISMATCH` / `AUTH_OBJECT_ID_MISMATCH` / `AUTH_OBJECT_ID_OR_GEOMETRY_MISMATCH` | `1` | 对象几何或 KiCad UUID 与目标板实时对象或授权对象不匹配 |
| `AUTH_REMOVAL_CAP_EXCEEDED` | `1` | 拆线数量超出 `max_removed_*` 上限 |
| `UNAUTHORIZED_COPPER_ZONE_REMOVAL` | `1` | 补丁尝试删除铜区 |

---

## 4. 正式调用示例（仅在 `01_QA` 独立准入通过且 `00_MASTER` 发布 `SNAP-1` 后使用）

### 4.1 仅读取目标工程并冻结外部目标清单（只读，不修改工程）

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py freeze-manifest \
  --target <SNAP1_PCB.kicad_pcb> \
  --out <SNAP1_TARGET_MANIFEST.json> \
  --snapshot-version SNAP-1
```

### 4.2 零拆线增量补丁正式应用

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <SNAP1_PCB.kicad_pcb> \
  --patch <CANDIDATE_PATCH_V3.json> \
  --target-manifest <MASTER_SIGNED_TARGET_MANIFEST.json> \
  --out <OUTPUT_PCB.kicad_pcb> \
  --strict-sipi --enforce-process-rules \
  --report <APPLY_AUDIT_REPORT.json>
```

### 4.3 经 `00_MASTER` 外部授权的最小白名单拆线重布应用

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <SNAP1_PCB.kicad_pcb> \
  --patch <CANDIDATE_RIPUP_PATCH_V3.json> \
  --target-manifest <MASTER_SIGNED_TARGET_MANIFEST.json> \
  --auth-manifest <MASTER_SIGNED_RIPUP_AUTH.json> \
  --trusted-baseline <MASTER_TRUSTED_BASELINE.json> \
  --out <OUTPUT_PCB.kicad_pcb> \
  --strict-sipi --enforce-process-rules \
  --report <APPLY_AUDIT_REPORT.json>
```

---

## 5. 相关模板文件

- 目标哈希清单示例：[TARGET_MANIFEST_EXAMPLE.json](file:///d:/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree/engineering/eda/EDA-03/templates/TARGET_MANIFEST_EXAMPLE.json)
- 外部 MASTER 拆线授权清单示例：[MASTER_RIPUP_AUTH_EXAMPLE.json](file:///d:/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree/engineering/eda/EDA-03/templates/MASTER_RIPUP_AUTH_EXAMPLE.json)
- 外部 MASTER 可信基线锚点示例：[MASTER_TRUSTED_BASELINE_EXAMPLE.json](file:///d:/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree/engineering/eda/EDA-03/templates/MASTER_TRUSTED_BASELINE_EXAMPLE.json)
