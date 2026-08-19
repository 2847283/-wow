# 追逃 NEAT AI

这是一个 pygame-ce 追逃环境：chaser 和 runner 使用两个独立的 NEAT 种群共同进化。训练以“可恢复、安全提交、真实行为评估”为准，不以 fitness 单独判定效果。

## 环境安装

Windows 推荐 Python 3.12.7 或更新的 3.12 补丁版本。此项目在 Python 3.12.1 上多次遇到解释器原生内存错误，因此训练和评估入口会拒绝 Windows 上低于 3.12.7 的 Python 3.12。

三个 venv 的用途分工：`venv`（Anaconda 3.12.7）是唯一正式环境；`venv312`（CPython 3.12.1，历史故障版本）与 `venv314`（CPython 3.14.0）仅用于 `system-stability/` 多版本稳定性压测对照，不用于训练。2026-08-19 起三个 venv 均不再安装未使用的 NumPy（仓库内无 numpy 引用）。

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

运行工程门禁：

```powershell
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m pip check
venv\Scripts\python.exe -m compileall -q main.py config src tests
```

## 安全训练

新训练必须显式使用 `--fresh`，并写入独立 `runs/<run-id>`：

```powershell
venv\Scripts\python.exe main.py --seed 20260716 --fresh --run-id formal-20260716 train-safe 60
```

恢复同一训练时不传 seed，程序会继承 manifest 中的原 seed：

```powershell
venv\Scripts\python.exe main.py --run-id formal-20260716 train-safe 100
```

如果已经完成 100 代，该命令只打印完成提示，不会重置或写文件。显式 seed、NEAT 配置哈希、状态版本、neat-python 版本、传感器版本、地图版本或行为配置哈希不一致时会拒绝恢复。`--fresh` 也不会覆盖同名目录；需要使用新的 run id。

自定义状态路径会把模型、迷宫、manifest、选择结果和评估报告全部隔离在同一个父目录：

```powershell
venv\Scripts\python.exe main.py --seed 7 --fresh --state-path F:\training\experiment-a\state.pkl train-safe 3
venv\Scripts\python.exe main.py --state-path F:\training\experiment-a\state.pkl train-safe 20
```

训练目录使用 OS 排他锁；第二个写进程会立即失败。worker 崩溃或单代超过 300 秒时，supervisor 只重试尚未提交的当前代，超时重试使用 600 秒上限，每代最多 8 次且预算跨 supervisor 保留。Windows worker 先进入 kill-on-close Job Object 并通过启动门后才可读取 state；每次 attempt 的 PID、双流、退出码、manifest 前后哈希和提交核验均写入不可覆盖的取证目录。Windows 原生错误弹窗会在 CLI/worker 中被抑制，但错误仍保留供诊断。

## Checkpoint 结构与恢复

```text
runs/<run-id>/
├── manifest.json                 # 唯一提交点，最后原子替换
├── training_state.pkl            # 原子状态镜像；恢复以 manifest 为准
├── .training.lock
├── generations/
│   ├── initial-<transaction>/
│   │   ├── state.pkl
│   │   ├── mazes.pkl
│   │   └── generation_manifest.json
│   └── 000000-<transaction>/
│       ├── chaser_gen0.pkl
│       ├── runner_gen0.pkl
│       ├── chaser_final.pkl
│       ├── runner_final.pkl
│       ├── chaser_navigation_anchor.pkl
│       ├── runner_navigation_anchor.pkl
│       ├── runner_self_gen0.pkl
│       ├── runner_route_gen0.pkl
│       ├── runner_route_balanced_gen0.pkl
│       ├── mazes.pkl
│       ├── state.pkl
│       └── generation_manifest.json
├── metadata/
│   ├── training-attempts/
│   ├── selection-work-v30/candidate-protocol-5/
│   └── selection.json            # 仅全部硬门通过后冻结
└── evaluations/final.json
```

每个文件先写临时文件、`fsync`，再原子替换。整代文件进入不可变目录后，状态镜像先更新，根 manifest 最后提交。崩溃可能留下未引用的取证目录，但恢复只加载 manifest 指向且 checksum 完整的最后一代；损坏或不兼容 pickle 不会静默加载。

首次全新训练前，旧 `checkpoints/` 会完整复制到 `runs/_legacy/<timestamp>/checkpoints/`，并生成逐文件 SHA-256 清单。源文件不会删除或覆盖。

### 长期归档

`runs/` 是本地忽略目录，需要长期保存训练证据时使用归档工具（只读源目录，不改动 run 内任何文件）：

```powershell
.\tools\archive_run.ps1 -RunId runner-hof-topology-formal-20260811-v1
.\tools\archive_run.ps1 -RunId runner-hof-topology-formal-20260811-v1 -Destination F:\training-archive
```

默认输出到被忽略的 `archives/`，产物为 zip + 逐文件 SHA-256 清单 + zip 自身 sidecar；校验完整性用 `.\tools\archive_run.ps1 -Verify -Zip <zip路径>`。无 `manifest.json` 的目录会被拒绝归档。

## Checkpoint 选择与评估

选择集与训练集使用不同 seed 和地图指纹。选择器只比较同一代的 chaser/runner 组合，避免跨代拼接。candidate protocol 5 显式检查普通 champion 与 navigation-anchor chaser，分别配合同代 runner champion、self specialist、route specialist 和 balanced-route specialist，共 8 个逻辑组合；相同来源 SHA 的同代组合只运行一次 worker，但保留等价 variant 元数据。候选类型、来源文件和两个 SHA-256 都会写入 schema v2：

```powershell
venv\Scripts\python.exe main.py --run-id <new-run-id> select-best 24
```

当前 suite v30 的选择门要求 route-greedy 与 self-play runner 生存率均为 25%–50%，blocked30 为 0，wall event 不超过 5%，ABAB 与恢复依赖不超过 10%，恢复不超过 20 帧，并限制 chaser 对 random 的回归。基线和每一代评估使用一次性 worker，结果原子保存到 `metadata/selection-work-v30/candidate-protocol-5/`；原生退出只重试未完成的当前项。没有候选通过全部硬门时只保留版本化 diagnostics，不会写 `selection.json`，也不能运行 final。

最终测试至少 48 张地图，包含 corridor、rooms、sparse 三种结构、随机出生点、镜像和交换出生点。选择完成后只运行一次：

```powershell
venv\Scripts\python.exe main.py --run-id <new-run-id> evaluate-final 48
```

`evaluations/final.json` 已存在时命令会拒绝覆盖。一次报告同时比较选中模型、旧 final、旧 best、stationary、random、route-greedy 和历史 champion，并记录：

- 捕获率与生存率；
- 平均帧数、最近路线距离、最终路线距离；
- chaser/runner 撞墙率、停滞率、访问格数和路线进展。

普通 `evaluate` / `evaluate-best` 使用选择数据，只用于开发诊断，不是最终测试。

## Play 与 Watch

先完成选择，再运行：

```powershell
venv\Scripts\python.exe main.py --run-id runner-hof-topology-formal-20260811-v1 play chaser
venv\Scripts\python.exe main.py --run-id runner-hof-topology-formal-20260811-v1 play runner
venv\Scripts\python.exe main.py --run-id runner-hof-topology-formal-20260811-v1 watch
```

Play 使用固定 12 图 demo suite 的第一张；Watch 循环全部 12 张，覆盖 corridor/rooms/sparse 以及 base、mirror、swapped、mirror-swapped。方向键或 WASD 为最后按下方向优先，并保留 6 帧转弯缓冲；首选方向受阻时会尝试仍按住的最近合法方向。Esc/关闭窗口退出。Watch 中 `R` 重开当前地图，`N` 切换下一张，Esc/关闭窗口退出；每局结束会自动切图。Play/Watch 中按 `F3` 可切换导航诊断层，查看网络原始动作、合法掩码、最终动作、连续事件、waypoint、恢复原因和冷却。

## 训练行为设计

当前 `projected-threat-suppression-policy-v27` 使用 20 输入、5 输出：在 waypoint、路线距离、四向合法性、四向目标增益、穿行动作与上一动作的基础上加入威胁态，并用 chaser 上一动作投影同步一步捕获风险。runner 在威胁区抑制会导致下一步被截获的合法动作，同时保留网络决策、waypoint 和有限 NavigationGuard 的职责边界；它仍在最远 8 格的前沿重选短期目标，有非死路候选时排除叶节点。

旧 v3/v4/v20 等 champion 仍按各自版本生成观察并为当前 20 输入接口补零；旧 run 可只读 play/watch/evaluate，但不能用 v27 语义恢复训练。控制器在 argmax 后继续使用本地合法动作掩码，并记录网络原本想撞墙的次数。

神经网络控制的角色共享状态化 `NavigationGuard`。连续 8 帧非法请求或实际受阻、30 帧没有新格/半格目标进展，或 4 次格子转移形成 ABAB 时，会沿 waypoint 有限恢复最多 20 帧，之后冷却 30 帧。原始坏请求仍计入遥测；每次恢复与往返帧都使用有界惩罚。训练同时使用：

- 当代 self-play 对手；
- 按可执行表型去重的有界 Hall of Fame 历史 champion；runner 的 HOF 地图按代轮换补足三种拓扑；
- stationary、route-greedy 和逐代轮换的 seeded-random runner；
- 访问格、逃生进展、撞墙和停滞的有界塑形。

地图生成要求 corridor/rooms 的显式门洞至少连续 2 格，sparse 拒绝没有舒适路线的布局。移除上下或左右同时被墙夹住的一格通道后，出生点仍必须连通；随机出生点只从同一舒适连通分量选择。路线查询按目标缓存 BFS 距离场，不再构造平方级全源路线表。

## 2026-07-19 实验状态

`navigation-runner-20260719-v1` 已完成 40 代，但 24 图 selection v2 的 40 个同代组合均未通过全部导航硬门；没有冻结 selection，也没有运行 final。gen39 的 runner 对 route-greedy 与 self-play 生存均为 45.8%，chaser 对 random 捕获为 100%，但 ABAB 和恢复依赖仍明显超标。该 run 只能作为失败证据与后续开发输入，不能当作已发布模型。完整记录见 `reports/2026-07-19-navigation-runner-v4-evaluation.md`。

## 2026-08-02 正式 v20 状态

`navigation-runner-anchor-selection-20260801-v1` 已完成 40 代。selection v2 seed `2026080136` 在 24 图上冻结 gen17 的同代 `navigation-anchor-chaser + runner-champion`：self-play 与 route-greedy 生存率均为 50%，chaser 对 random 捕获率 100%，blocked30/wall 为 0%，ABAB 最大 4.2%，恢复依赖最大 4.2%。唯一一次 48 图 final v2 seed `2026071903` 中，self-play 与 route-greedy 生存率均为 43.8%，random 捕获率为 100%。完整记录见 `reports/2026-08-02-navigation-runner-v20-final.md`。

真实 GUI 已验证 watch 显示并完整循环 12 张 demo 地图、两种 play 角色均可加载以及标题栏关窗无窗口残留；后续窗口操作也验证了 F3/R/N/Esc。用户于 2026-08-02 明确取消人工验收，因此物理键盘与 20 局人工对战不再是发布硬门；行为平衡继续以未泄漏的自动化开发/选择套件判断。

## 2026-08-13 正式 v27 / suite v30 状态

当前冻结模型位于 `runner-hof-topology-formal-20260811-v1`。该 run 使用 seed
`2026080256` 完成 40 代，根 manifest 为 `generation=39`、
`next_generation=40`。candidate protocol 5 的 suite v30 selection seed
`2026080272` 在 24 图上冻结 gen24 的同代
`navigation-anchor-chaser-balanced-route-runner`；选择值为 self-play 生存
29.2%、route-greedy 生存 50%、random 捕获 100%，两侧 blocked30/wall event
均为 0，ABAB 最大 4.2%，恢复依赖最大 4.2%。

唯一一次 final seed `2026080273` 的 48 图结果为 self-play runner 生存 22.9%、
route-greedy 生存 50%、random 捕获 100%。self-play 比 v30 的 25% 下限少一局，
必须作为泛化回退保留；不得重跑或据此继续使用该 final 调参。final SHA-256 为
`BE03E6D840702E209392C34DDE7EC099FFD8B85631B48F8301A4663E0CF811D6`。
完整记录见 `reports/2026-08-13-runner-balanced-challenge-v30-final.md`。

完整门禁为 `286 passed`，`pip check`、`compileall`、`git diff --check` 通过。
训练与 selection 中仍出现过随机 `0xC0000005` 和不一致的 Python 异常；事务、
worker gate 与一次性进程已把故障限制在未提交 attempt，但底层系统不稳定性没有根治。

## 2026-08-19 系统稳定性压测与仓库卫生

新增 `system-stability/` 目录：纯标准库解释器压测工具 `stress_system.py` 与多解释器矩阵 `run_matrix.ps1`，用于对 AGENTS.md §13 记录的"对象随机损坏 / access violation"做软件侧取证，不加载任何游戏代码：

```powershell
.\system-stability\run_matrix.ps1                        # 首轮：3 解释器 × 2 模式 × 2 轮 × 60 秒 × 4 worker
.\system-stability\run_matrix.ps1 -Rounds 10 -Seconds 300 -Workers 8   # 长时浸泡
```

首轮矩阵（`system-stability/results/20260819-191912/`）：venv(3.12.7) / venv312(3.12.1) / venv314(3.14.0) × threads/processes 共 6 格全部通过，每轮操作数约 15–50 万，摘要快照逐点一致、无异常退出。压测通过是弱证据（历史故障零星出现在数小时训练中），未复现不代表系统稳定；长时浸泡与判定标准见 `system-stability/README.md`。

仓库卫生：三个 venv 中未使用的 numpy 2.5.1 已卸载；`config/neat_config_small.txt` 注明为小种群回归测试专用；gitignore 的 `disabled/` 垃圾目录已删除；新增 `tools/archive_run.ps1` 长期归档工具；CI 新增 Python 3.13/3.14 实验性 job（`continue-on-error`，仅作可移植性探路）。
