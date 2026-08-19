# system-stability：系统稳定性压测

## 目的与背景

本目录针对 AGENTS.md §13 记录的未根治故障做**软件侧取证**：

> 本机曾出现 `python.exe` access violation（0xC0000005）和"对象随机变成
> 不可能类型"的故障，例如字符串、deque 或迭代器表现成其他类型。故障曾跨
> Anaconda Python 3.12.7 与官方 CPython 3.14.0 出现，崩溃行不固定。

`stress_system.py` 是纯标准库压测工具，**不加载任何项目游戏代码**（不 import
pygame/neat/src），只压 Python 解释器本身：

- 若纯 Python 压测可复现异常 → 证据指向系统/硬件稳定性分支（后续 BIOS、
  内存测试、干净启动等系统级诊断需用户明确授权）；
- 若多个版本都压测干净 → 重点转向排查游戏代码与解释器的交互，并建议更
  长时间的浸泡测试。

## 目录结构

```text
system-stability/
├── stress_system.py   # 压测工具（纯标准库，可单独运行）
├── run_matrix.ps1     # 多解释器 × 多模式矩阵运行器
├── README.md
└── results/           # 本地证据，已加入 .gitignore
    └── <时间戳>/
        ├── aggregate.json          # 汇总表（含每格 verdict 与 exit code）
        ├── venv-threads/
        │   ├── python-version.txt  # 解释器 -VV 输出
        │   ├── run.log             # 全部 stdout/stderr（faulthandler 也写这里）
        │   ├── summary.json        # 每轮 digest、ops、violations 明细
        │   └── round-<n>.json      # 单轮明细（当前版本 summary 内含全部轮次）
        └── ...
```

## 用法

### 冒烟测试（约 10 秒）

```powershell
.\venv\Scripts\python.exe .\system-stability\stress_system.py --mode threads    --rounds 1 --seconds 5 --workers 2 --out-dir .\system-stability\results\smoke-t
.\venv\Scripts\python.exe .\system-stability\stress_system.py --mode processes --rounds 1 --seconds 5 --workers 2 --out-dir .\system-stability\results\smoke-p
```

### 首轮矩阵（约 15 分钟：3 解释器 × 2 模式 × 2 轮 × 60 秒 × 4 worker）

```powershell
.\system-stability\run_matrix.ps1
```

矩阵默认覆盖：

| venv 目录 | Python 版本 | 备注 |
|---|---|---|
| `venv` | Anaconda 3.12.7 | 正式训练环境 |
| `venv312` | CPython 3.12.1 | **历史上反复出原生内存错误的版本**，压测价值最高 |
| `venv314` | CPython 3.14.0 | 与系统 python 同版，系统 python 默认去重跳过 |

### 长时浸泡（证据更强；建议夜间或空闲时段）

```powershell
.\system-stability\run_matrix.ps1 -Rounds 10 -Seconds 300 -Workers 8
```

### 只压一个解释器

```powershell
.\system-stability\run_matrix.ps1 -Interpreters @("venv") -Modes @("processes") -Rounds 4 -Seconds 120
```

## 判定标准

每格（解释器 × 模式）读 `summary.json` 的 `verdict`，并结合 `run.log`：

**失败信号（任一命中即 fail，需立即保留现场）：**

1. 进程退出码 `0xC0000005`（access violation）或其它非零退出码；
2. `summary.json` 中任一 worker 的 `violations` 非空：
   - `slot`：`type(x) is 期望类型` 被破坏，或内容与影子副本不一致
     （字符串/deque/迭代器"变成"其它类型正属于此类）；
   - `exception`：worker 抛出"不可能"的异常（如 `'list' object has no
     attribute 'append'`）；
3. 同轮所有 worker 在共同校验点的摘要快照序列不一致（同一 seed 必须产生
   完全相同的结果；摘要已按排序构造，对 PYTHONHASHSEED 不敏感；
   `summary.json` 中 `digests_match=false`）；
4. `run.log` 中出现 `dump_traceback_later` 兜底转储（进程卡死触发）；
5. `run.log` 中出现 `verdict=fail` 或 `executor failure`。

**通过（pass）**：所有轮次、所有 worker 无 violation、digest 一致、退出码 0。

## 证据强弱（重要）

- **压测失败是强证据**：立即停止，保留 `results/<时间戳>/` 全部文件，按
  AGENTS.md §13 转入系统级诊断（需用户授权）。
- **压测通过是弱证据**：历史故障是在数小时训练中零星出现的，短时间通过
  不能证明系统稳定。首轮矩阵的意义是建立基线、验证工具、排除"立即可复现"
  的损坏；结论要写成"在 X 轮 × Y 秒内未复现"，而不是"系统稳定"。

## 工具设计要点（供后续维护者）

- 确定性 workload：同轮所有 worker 用同一 seed 跑完全相同的操作序列。每轮
  按墙钟时间结束，操作数可能不同，因此每个校验点（每 `check-every` 个操作）
  记录摘要快照，在共同快照索引处逐点比对；任何不一致即损坏或非确定性。
- 类型槽位 + 影子副本：list/dict(字符串键/整数键)/deque/set/bytearray 每类
  多槽位，周期性全量校验精确类型与内容。
- 陷阱对象：字符串、字节串、元组内容不变性；小整数身份陷阱（依赖 CPython
  小整数缓存，属 CPython 特有能力）；列表迭代器精确类型；生成器逐步推进并
  核对输出（锻炼生成器帧状态）。
- 分配/GC 压力：推导式、1–4 MB 字节块、循环引用 + 定期 `gc.collect()`、
  itertools 链路。
- 看门狗：每轮 `dump_traceback_later(seconds+20, exit=True)`，健康 worker
  必然在 deadline 前退出；只有卡死（损坏性死锁）才会触发转储退出。
- 退出码约定：0=通过；3=检测到失败信号；非 0/非 3=解释器原生异常
  （如 0xC0000005 即为 access violation 的直接证据）。

## 已知限制

- `threads` 模式受 GIL 限制，CPU 并行度有限；`processes` 模式是真正独立的
  python.exe，更接近训练 worker 的进程形态。
- 小整数身份陷阱依赖 CPython 实现细节；若未来换成 PyPy/Jython 会误报，
  本项目只压 CPython，无此问题。
- `venv312` 是 3.12.1，项目训练入口会拒绝该版本；这里仅作为历史故障版本
  的压测证据使用，不用于训练。
- digest 跨 Python 版本理论上应一致（random/float repr 算法稳定），但仅作
  参考，硬判定以同轮同解释器为准。
