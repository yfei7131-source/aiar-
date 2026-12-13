# DEC-191 复核说明

所有路径相对于工程候选目录。研究源码用 UTF-8。命令在 PowerShell 下运行，保持 Python 断言启用，不用 -O。只读复核不需要执行提交、发信、联网抓取或原生 CAD 工具。

## 外包校验

先用可信仓库候选版本中的脚本。参数也可为唯一外包的绝对路径。验证器只读 ZIP 字节，不将成员解压到工作树。

```powershell
python -B verify_delivery.py delivery/HALO_INT02_CONVERGENCE_01_DELIVERY.zip
```

程序核对两层 CRC、路径、别名、目录穿越、重复项、单独摘要和回执。内层清单不列自身与 SUMS，SUMS 只排除自身。内层成员与新增 Git 文件一一对应。回执中的 GitHub 读取证据可离线核对，单独向 GitHub 查询仍是中央独立复核的工作。外包摘要保存在本地检查点，未形成自引用。

## 已有归档上的只读检查

本地仓库应具有 T0.json 绑定的工程父和同级两个归档。05 只读仓库原路径为工程仓库的兄弟目录 aiar-scm-02。全量重新分析需要其固定对象。单独内包不含历史仓库或供应商 PDF。

```powershell
python -B validate_stage.py --check
```

该命令重核固定测试名单、持久化记录、两个归档原件、跨组链接和控制结论，不重跑历史科研。缺依赖会停止。JOINT_VALIDATION.json 的 PASS 仅表示相应断言成立。例如 TB6 断言要求保留失败。

## 仅在需要独立复现实验时

在获准的隔离候选检查副本中保留目录层级、原有同级归档及固定 Git 对象。输出路径须全新且位于该候选的 delivery 下。下列两条命令分别对应原 18 项与故意撤去父依赖的对照。后者不移动或删除原件。

```powershell
python -B regression.py --out delivery/replay-full
python -B regression.py --out delivery/replay-missing --without-parent
```

完整组预期退出 0，缺依赖组预期退出 3。测试脚本只取固定脚本中的原函数体，候选回调为两个正例补充明确标识的合成证据。中央反例依据固定验收描述重建。比对测试 ID、预期、实际、退出码及归档前后哈希。运行地点和时间可不同。

只读证据变换依次为 native.py、safety.py、interfaces.py、facts.py、digital.py、cost.py。它们会写出候选数据，禁止在已封包目录直接执行。对照时用独立获准副本，沿用 PUBLIC_READS.json 的原厂资料版本。trace.py 和 ledger.py 仅供首次生成，依赖原始运行日志及首次工作区。t0.py 记录目录尚不存在时的实际准入逻辑。stage.py 只在固定父工作树下记录独立命令，拒绝覆盖同名运行日志。

## 日志及失败恢复

- T0.json 保留命令、退出码、原始输出或大对象字节数和摘要。固定中央与工程对象各用真实 commit、路径和 Git Blob 锁定。RUN_*.json 含命令、源码哈希、起始 UTC、墙钟耗时、stdout、stderr 和退出码。两个原始测试结果按字节复制。
- RUN_PAGES.json 如实记录系统拒绝执行 PowerShell 阅图脚本的退出 1。未改变策略，未授权重试该脚本。后续用已有 Codex Python 3.12.14 与 pypdfium2 5.14.0 只读渲染经 SHA256 固定的公开资料，RUN_VIS.json 记录六个页图摘要。其余研究脚本用已有 Python 3.14.6。原厂完整文件及中间页图不再分发。
- seal.py 是一次性封包与普通候选提交实现。不要在复核时调用。实际命令、返回码、父版本、远端 Tree、Compare、成员 Blob 对照、内包长度及 SHA256 保留在外层 DELIVERY_RECEIPT.json。首次执行以后的续作先读本地 delivery 下的检查点及真实分支，禁止重新提交已有版本。
- 资源为准入瞬时快照，任务跨中断，时间差不能作为有效工时。未公开的细分模型、Token、剩余配额、成本和等待时间保持 UNKNOWN。无独立效能倍率结论。
