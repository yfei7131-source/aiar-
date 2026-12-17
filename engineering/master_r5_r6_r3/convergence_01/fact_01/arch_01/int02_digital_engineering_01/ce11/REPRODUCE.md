# JOINT-11 数字复核

在离线隔离副本复核，工程相对根为 engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01/。GitHub 载荷 C 是逐文件原件。内包按根相对路径放置，parent/ 是 P 的三板原件，其他不变依赖见 VERSION_INDEX.json。内包唯一 T0 在 ce11/T0.json。下列命令不执行同步，也不要求操作仪器。

## 读取已存结果

用 KiCad 10.0.8 附带的 Python 3.11.5，NumPy 2.4.6，设置 PYTHONUTF8=1 及 PYTHONDONTWRITEBYTECODE=1。先校验包外 SHA256，再按 ce11/seal.py 的 inspect_pair 函数检查两层。在含 P 历史的载荷工作副本直接执行以下命令。它会重建摘要表，应使用独立的复核副本。

```powershell
$python = "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\python.exe"
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& $python ce11/crosscheck.py
& $python ce11/audit.py
& $python ce11/results.py
```

没有 Git 历史时可从内包在独立目录运行 crosscheck 的 measurements 和 budget。boards 的 src 可从 parent/ 读出。B_wave_inventory 的原始摘要对应 xz 解压内容。原始单位为 s、V、A，最后四列依次为 RB、RR、LB、LR。对每列乘 -1000 后分别取正负极值和绝对峰，不能跨槽平均。软件行为模型不替代实际电芯、许可或关断测试。

## 从 P 最小重放

在另一个一次性目录中使用 P，放入本轮 ce11 下的 Python 文件及 T0.json。保留输入原件，勿把任何测试放回历史目录。建立空 ce11/_run、ce11/log、ce11/iso。若从内包开始，令 parent/ 下三板作为初始输入。ce11/j.py 的快照只读取 P 的三板、规则和对应本地库。P 和 C 的实际标识见归档文件。下列为本轮运行次序及命令入口，按依赖重放。wsl 使用 Ubuntu-24.04，ngspice 42，FreeCAD 1.1.3。FreeCAD 解释器及依赖路径见 log/E_CAD.json，可等效替换为本机受许可安装位置。

```powershell
& $python ce11/j.py
& $python ce11/D.py build
& $python ce11/D.py verify
& $python ce11/F.py
& $python ce11/B.py
& $python ce11/A.py
& $python ce11/L.py
& $python ce11/stress.py
& $python ce11/C.py
& $python ce11/C2.py
& $python ce11/audit.py
```

D 的重放只需检查 _run/test 的三份结果与 C 对应 PCB 的字节一致性。复核者不执行 D.py publish。实际本轮在全部白名单、原生回归和远端父核验后执行了该子命令。独立 E 复核以 C 的三板作为输入，在一次性副本运行 log/E_CAD.json 指令及 E.py。E.py 只形成原麦失败板。M4 的冲突停止记录在 E_exclusions。两版 Mobile 使用不同输出目录。B、L、stress 均按文件名拒绝覆写。命令时间、返回码和命令行见 log，KiCad 违规退出码 5 由 JSON 逐项评审。网表的根层级前导斜线仅在分析时规范化。

## 证据边界

- 8 份导出网表仅移除 source 中的绝对工作目录，public_netlists.csv 记录脱敏前后字节、摘要及本机受控副本。受保护的绝对路径和临时目录不公开。厂商文档仅提供题名、版页和链接，无二进制、私有资料或工具分发。
- D_publish_stderr.txt 记录首次 Git 长路径读取失败，改用 cat-file blob 后才写入。C 首次纯文本比较发现 KiCad 根标签含前导斜线，保留同一原始网表并逐端点对照。原生拒绝结果与几何失败未删除。历史 F3 的截断证据仍由 P 保管。
- F_items 以告警、严重度和 UUID 对比较。KiCad 所报未连连接对可能在等效连通分量之间切换，另以逐网数量、实体铜、功能端点和焊盘校验约束。验证合格不等于允许布线或实物试验。
- CORE11 的分母是带计时的原生进程记录，未包含对话、设计生成、压缩或网络时间。P0/P1 比例仅说明这部分时间，不外推总体算力或工时。自动归档分母为本任务一次，状态以包外实际回读为准。
