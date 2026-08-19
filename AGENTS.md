# 追逃 NEAT AI：后续 AI 维护与操作指南

本文档是本仓库面向后续 AI 编码助手的首要上下文。处理改进、修复、训练、评估或发布任务前，先完整阅读本文，再按需阅读 `README.md`、测试和最近的评估报告。

## 1. 项目目标与判断标准

这是一个基于 `pygame-ce` 与 `neat-python` 的双种群追逃项目：

- `chaser`（红色）负责追捕；
- `runner`（蓝色）负责逃生；
- 两个角色分别由独立 NEAT 种群进化；
- 训练使用 self-play、Hall of Fame 历史对手和脚本基线；
- AI 是否变强必须由未参与训练和选择的独立地图评估，不能只看 fitness。

行为改进至少观察：捕获率、生存率、平均帧数、最近路线距离、最终路线距离、撞墙率、停滞率、访问格数和路线进展。

## 2. 当前已验证状态

基准提交：`6edf0f0 Harden training and improve held-out AI behavior`，已推送至 `origin/things2`。

本机正式训练产物位于：

```text
runs/formal-20260716-v3/
```

该目录是本地训练证据，受 `.gitignore` 忽略，不随 Git 提交上传。不要因为 Git 中没有这些文件而重新训练或覆盖它们。

已验证事实：

- 正式训练完成 40 代，根 manifest 为 `generation=39`、`next_generation=40`；
- 24 张独立选择地图选出的联合 chaser/runner 来自同一个第 31 代；
- 48 张最终测试地图只评估过一次，报告位于 `runs/formal-20260716-v3/evaluations/final.json`；
- 修改前基线位于 `baselines/2026-07-16-pre-optimization.json`；
- 人类可读报告位于 `reports/2026-07-16-training-safety-evaluation.md`；
- 验证时根目录测试为 `75 passed`，`pip check`、`compileall`、GUI play/watch 冒烟均通过；
- gen0/gen1 genome 确实发生变化；每代 `*_final.pkl` 与该代最后已评估 champion 一致；
- 旧 `checkpoints/` 的原文件哈希未被改变。

独立测试中的关键结果：

| 指标 | 旧 best self-play | 正式选中模型 self-play |
|---|---:|---:|
| 捕获率 | 12.5% | 47.9% |
| runner 撞墙率 | 92.4% | 0.9% |
| runner 访问格数 | 6.4 | 17.7 |

结果不是所有维度都提升：chaser 对 random runner 的捕获率从 43.8% 降到 39.6%。后续优化应把这项回归作为明确目标，但不得为了调高该数字反复查看或复用已经运行过的最终测试集。

### 2026-07-19 导航与 runner v4 历史状态

这是失败实验的历史记录：当时源码升级到导航/地图/runner v4，但新训练尚未通过选择门，因此当时可用的冻结模型仍是 `formal-20260716-v3` 第31代。

新增本地证据：

```text
runs/nav-runner-smoke-20260719-v1/
runs/navigation-runner-20260719-v1/
reports/2026-07-19-navigation-runner-v4-evaluation.md
```

已验证事实：

- 当时兼容边界为 `STATE_VERSION=9`、`sensor_version=runner-tactical-gain-v4`、`maze_version=comfortable-routes-v2`、selection/final schema v2；
- manifest 新增 `behavior_config_sha256`，覆盖速度、导航阈值、导航奖励与行为版本；旧 run 可只读 play/watch/evaluate，但不得恢复到新语义；
- 当时根目录为 `105 passed`，`pip check`、`compileall`、`git diff --check` 通过；corridor/rooms/sparse 各扫描 1000 个 seed，共 3000 个布局全部通过；
- 3 代 smoke 已验证人为中断、无 seed 恢复、排他锁、checksum、genome 变化、final=champion 和 no-op；
- `navigation-runner-20260719-v1` 完成 40 代，根 manifest 为 `generation=39`、`next_generation=40`；训练期间原生故障均限制在未提交 worker 并成功重试，底层故障仍未根治；
- selection v2 seed `2026071902` 已完整评估 40 代，没有任何一代通过全部硬门；仅生成 `metadata/selection-diagnostics.json`，没有 `selection.json`；
- gen39 的 runner 对 route-greedy 生存为 45.8%，self-play 生存为 45.8%，chaser 对 random 捕获为 100%，但两侧 ABAB 事件和恢复依赖严重超标；
- 4.25 速度分支没有启动，因为规则要求“导航门已通过但 runner 生存低于 25%”，本轮导航门未通过；
- 当时 final v2 seed `2026071903` 没有运行、没有查看；该 seed 后来只在 2026-08-02 合格 selection 冻结后运行了一次；
- 当前 Codex 执行桌面不能枚举 SDL 窗口，2026-07-19 的真实 GUI 人工门没有完成。不得把已运行的 watch 循环当作窗口、按键或 20 局人工验证通过。

### 2026-08-02 导航与 runner v20 冻结状态

当前可用的冻结模型已经更新为：

```text
runs/navigation-runner-anchor-selection-20260801-v1/
```

最新人类可读报告：

```text
reports/2026-08-02-navigation-runner-v20-final.md
```

已验证事实：

- 当前兼容边界为 `STATE_VERSION=9`、`sensor_version=nonbacktracking-gain-policy-v20`、`maze_version=comfortable-routes-v2`、selection/final schema v2；正式网络为 19 输入、5 输出；
- `behavior_config_sha256=90eed4f6b440e058a4b8cb4c70ea29b62e03c80daa3092a55200ea35cf9167ee`，导航 initializer 为 `anchored-momentum-prior-v6`；
- 根目录完整门禁为 `173 passed`，`pip check`、`compileall`、`git diff --check` 通过；此前 corridor/rooms/sparse 各 1000 个 seed、共 3000 个布局扫描全部通过；
- 3 代 smoke `navigation-runner-selection-variant-smoke-20260801-v1` 验证了 fresh、无 seed 恢复、checksum、anchor 独立文件、genome 变化、final=champion、无临时文件和 no-op；
- 正式 run 使用 seed `2026080144` 完成 40 代，根 manifest 为 `generation=39`、`next_generation=40`；40 代两个种群的 champion 哈希均各不相同，所有代 final=champion；
- 正式 gen19 worker 曾发生一次 `3221225477` access violation，未提交代由 supervisor 重试成功；底层故障仍未根治；
- selection v2 seed `2026080136` 在 24 图上冻结 gen17 的 `navigation-anchor-chaser + runner-champion`。两个来源均为 gen17 的独立 checksum 文件，不能改写或跨代替换；
- selection 指标：self-play runner 生存 50%，route-greedy 生存 50%，chaser 对 random 捕获 100%，两侧 blocked30/wall 为 0%，ABAB 最大 4.2%，恢复依赖最大 4.2%，最大恢复 2 帧；
- final v2 seed `2026071903` 已且只已运行一次，报告 SHA-256 为 `51A117699497E7A18EE331C07319CC8AF9E57989E9477400E984D1CCD54559C2`；不得覆盖或重跑；
- final 48 图：self-play runner 生存 43.8%，route-greedy 生存 43.8%，chaser 对 random 捕获 100%，两侧 blocked30 为 0%；
- 固定 demo seed `2026080201` 生成 12 张 UI 地图，三种结构各 4 张并覆盖 base/mirror/swapped/mirror-swapped；play 使用第一张，watch 循环全部 12 张；
- 修复 demo suite 后已真实看到 watch SDL 窗口显示 `/12`，日志覆盖 1–12 并观察到 12→1 回绕；`play chaser` 与 `play runner` 也都用冻结 gen17 成功打开、显示正确角色并经标题栏关闭，三个 stderr 均为空且没有窗口残留；
- 后续真实窗口操作已看到 F3 诊断层、R 重开、N 换图和 Esc 退出生效；但用户于 2026-08-02 明确取消人工验收，因此键盘操作和 20 局人追 runner 不再是发布硬门，也不得把脚本化操作结果伪称为人工平衡结论。

### 2026-08-13 导航与 runner v27 / suite v30 冻结状态

当前可用的冻结模型已经更新为：

```text
runs/runner-hof-topology-formal-20260811-v1/
```

最新人类可读报告：

```text
reports/2026-08-13-runner-balanced-challenge-v30-final.md
```

已验证事实：

- 当前兼容边界为 `STATE_VERSION=9`、`sensor_version=projected-threat-suppression-policy-v27`、`maze_version=comfortable-routes-v2`、selection/final schema v2；正式网络为 20 输入、5 输出，速度为 chaser 5.0 / runner 4.25；
- `behavior_config_sha256=2ddcdffc0684c7ce6d705dc439c35154190ce5af5a5e65ff5cbd68034ad64a4b`；HOF 使用 AllocationLight 可执行表型去重，runner HOF 保持单个历史 chaser 跨两图复用并轮换训练拓扑；
- candidate protocol 5 预声明 8 个同代组合：两个 chaser 来源分别配合 runner champion、self、route 和 balanced-route specialist；同代来源 SHA 相同的组合只运行一个 canonical worker；
- 正式 run 使用 seed `2026080256` 完成 40 代，根 manifest 为 `generation=39`、`next_generation=40`，manifest SHA-256 为 `8D158B74C94625943D7B839D6612639F6E8D78E114655D8328A9BC36CCDC3ACD`；
- 原始 45%–65% self-play / 5% ABAB 门太难。用户要求简化后，self-play 改为 25%–50%；v29 仍只差 ABAB，随后 v30 将 ABAB 上限改为 10%。两次调整都因查看过前一 suite 而换用全新、互不重叠的 suite，旧结果只作开发证据；
- suite v30 selection seed `2026080272` 在 24 图上评估 176 个 canonical 候选，22 个通过；冻结 gen24 的 `navigation-anchor-chaser-balanced-route-runner`，chaser/runner 来源和 SHA 均与 gen24 manifest 一致；
- selection 指标：self-play runner 生存 29.2%，route-greedy 生存 50%，chaser 对 random 捕获 100%，两侧 blocked30/wall event 为 0%，ABAB 最大 4.2%，恢复依赖最大 4.2%，最大恢复 2 帧；
- selection SHA-256 为 `F42156154AC5C9A953B13E968CEC72EE6C7051B82F42BB7E728980A2060C53A1`；
- suite v30 final seed `2026080273` 已且只已运行一次，报告 SHA-256 为 `BE03E6D840702E209392C34DDE7EC099FFD8B85631B48F8301A4663E0CF811D6`；不得覆盖、重跑或据此继续调参；
- final 48 图：self-play runner 生存 22.9%，比 v30 的 25% 下限少一局；route-greedy 生存 50%，chaser 对 random 捕获 100%，self-play 两侧 blocked30/wall event 为 0%。该泛化回退必须如实保留，不能把 selection 通过描述成 final 全面通过；
- 根目录完整门禁为 `286 passed`，`pip check`、`compileall`、`git diff --check` 通过；corridor/rooms/sparse 各 1000 个 seed 的既有 3000 图扫描保持通过；
- 训练与 v30 selection 都出现过随机 access violation / 不一致 Python 异常。每 attempt 证据、Windows worker gate、Job Object、持久重试预算、checksum 和原子 manifest 已限制未提交故障，但底层系统不稳定性仍未根治；
- 用户取消人工验收的决定继续有效。GUI 只作可选诊断，不以物理键盘或 20 局人工对战阻塞维护或发布。

### 2026-08-19 系统稳定性压测与仓库卫生

新增 `system-stability/` 目录：纯标准库解释器压测工具 `stress_system.py`（类型槽位+影子副本校验、摘要快照比对、faulthandler 看门狗、线程/独立子进程两种模式）与多解释器矩阵 `run_matrix.ps1`。

已验证事实：

- 首轮矩阵 `results/20260819-191912/`：venv(3.12.7)/venv312(3.12.1)/venv314(3.14.0) × threads/processes，2 轮 × 60 秒 × 4 worker 共 6 格全部 pass，每轮操作数约 15–50 万，无异常退出、无转储、摘要快照逐点一致；
- 压测通过是弱证据：历史故障是在数小时训练中零星出现的，首轮未复现不能证明系统稳定；长时浸泡命令见 `system-stability/README.md`；
- 三个 venv 中未使用的 numpy 2.5.1 已卸载（含 pip 半卸载遗留的 `~umpy*` 重命名目录），卸载后三个 venv `pip check` 均通过；仓库内无任何 numpy 引用；
- `config/neat_config_small.txt` 已加注释说明其小种群回归测试专用用途；
- gitignore 的 `disabled/` 误拷贝垃圾目录已删除；
- 新增 `tools/archive_run.ps1` 长期归档工具（详见 §14.6），`archives/` 已加入 `.gitignore`；
- CI 新增 `test-experimental` job（Python 3.13/3.14，`continue-on-error`），仅为新解释器可移植性探路，不阻断门禁。

## 3. 不可破坏的安全约束

后续 AI 必须遵守以下规则：

1. 不删除、移动或覆盖 `checkpoints/`、现有 `runs/` 或其中任何已提交代。
2. 不直接修改 pickle、manifest、selection 或 final JSON 来“修复”结果。
3. 新训练必须使用新的唯一 `run-id` 和显式 `--fresh`。
4. 恢复训练不得指定新的 seed；省略 seed，使其继承 manifest 中的原 seed。
5. 同一个 run 已达到目标代数时应 no-op，不得重置。
6. 配置哈希、seed、state 版本、NEAT 版本或 sensor 版本不兼容时必须拒绝恢复；只能另建 fresh run。
7. 根 `manifest.json` 是训练提交点。恢复只相信 manifest 指向且 checksum 完整的最后一代。
8. 不混拼不同代的 chaser 和 runner；checkpoint 选择必须评价同一代联合组合。
9. 训练集、选择集和最终测试集必须保持隔离。
10. 最终测试只在选择完成后运行一次；已有 `evaluations/final.json` 时不得覆盖。
11. 不能用训练 fitness 代替真实行为评估，也不能隐瞒基线回归。
12. 工作区可能包含用户改动。修改前先运行 `git status --short --branch`，不得覆盖无关改动。

## 4. 环境与基础命令

平台主要为 Windows PowerShell。始终从项目根目录运行，并优先使用项目虚拟环境中的解释器：

```powershell
cd "F:\东西\智能体\项目\ai小玩意2"
.\venv\Scripts\python.exe -VV
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

运行依赖：

- `pygame-ce==2.5.7`
- `neat-python==2.0.0`

测试依赖独立放在 `requirements-dev.txt`。不要重新加入未使用的 NumPy。2026-08-19 已验证：三个 venv（`venv`、`venv312`、`venv314`）中的 numpy 2.5.1 均已卸载，仓库内无任何 `import numpy` 引用，卸载后各 venv `pip check` 通过。

Windows 下项目会拒绝低于 3.12.7 的 Python 3.12。终端显示中文乱码不代表源文件损坏；读取文本时显式使用 UTF-8，不要仅因终端乱码就批量重写文件。

三个 venv 的用途分工：

- `venv`：唯一正式环境（Anaconda Python 3.12.7），训练、评估、play/watch、门禁均用它；
- `venv312`：CPython 3.12.1，历史上反复出现原生内存错误的版本，**只用于** `system-stability/` 多版本稳定性压测对照，不用于训练；
- `venv314`：CPython 3.14.0（与系统 python 同版），**只用于** `system-stability/` 压测对照，不用于训练。

不要删除或重建 `venv312`/`venv314`，它们是多版本压测矩阵的证据环境。

## 5. 代码结构与职责

| 文件 | 主要职责 | 修改时重点 |
|---|---|---|
| `main.py` | CLI 入口、命令路由、Windows 崩溃弹窗抑制 | 保持参数向后兼容；不要让普通命令绕过安全训练语义 |
| `config/game_config.py` | 游戏、训练、奖励、Hall of Fame 参数 | 参数变化必须有行为评估，不只看 fitness |
| `config/neat_config.txt` | 正式 NEAT 网络配置 | 输入数、种群等变化会改变兼容边界和配置哈希 |
| `config/neat_config_small.txt` | 小种群（pop_size=4）回归测试专用配置，仅供 `tests/test_training_loop.py` 等快速回归使用 | 不得用于正式训练；与正式配置的差异要同步反映在测试预期中 |
| `src/project_paths.py` | 基于项目文件位置解析路径 | 不得重新依赖当前工作目录 |
| `src/game_env.py` | 动作、碰撞、胜负和角色遥测 | 保持训练、评估、play 使用同一环境语义 |
| `src/maze.py` | corridor/rooms/sparse 地图、随机出生、镜像、交换出生 | 保持地图连通且数据集可复现 |
| `src/sensors.py` | 路线距离场、追捕/逃生 waypoint、v27 20维威胁投影观测与旧版本兼容 | 修改语义时更新 sensor 版本并覆盖兼容测试 |
| `src/controller.py` | 网络输出、argmax、合法动作掩码 | 必须保留 attempted-wall 统计，不能静默抹除行为问题 |
| `src/navigation_guard.py` | 连续导航事件、有限 waypoint 恢复、冷却和诊断 | 保持触发阈值、有界恢复和原始坏请求可观测 |
| `src/human_input.py` | 最后按下方向优先和 6 帧转弯缓冲 | 不得加入人类专属穿墙或物理判定 |
| `src/behavior_config.py` | 行为兼容配置的规范化 SHA-256 | 速度、奖励或恢复阈值变化必须改变哈希 |
| `src/neat_evaluator.py` | self-play、脚本/Hall of Fame 对手、fitness 塑形 | 奖励必须有界，避免单项奖励吞噬真实目标 |
| `src/run_layout.py` | run 路径、自定义 state 隔离、排他锁、旧产物迁移 | Windows/POSIX 锁语义都要测试 |
| `src/checkpoint_io.py` | 原子写入、fsync、SHA-256、manifest、兼容性校验 | 任何异常路径都不能提交半代或静默加载损坏 pickle |
| `src/resilient_training.py` | safe resume、每代 worker、超时重试、状态推进 | 只重试未提交代；只有整代完整后推进 next_generation |
| `src/evaluation_suites.py` | 训练/选择/最终地图集与固定 seed | 三个数据集指纹必须不相交 |
| `src/checkpoint_selection.py` | 同代候选协议、联合 checkpoint 选择、硬门和一次性评估 worker | 只允许预声明且带来源哈希的同代组合；禁止跨代拼接；失败只写 diagnostics |
| `src/performance_eval.py` | 对局统计、脚本/历史基线、最终报告 | 最终报告不可覆盖；指标增删要保持 schema 清晰 |
| `src/play_loop.py` | 人类对 AI | 人类角色由 `play chaser|runner` 指定 |
| `src/watch_loop.py` | AI 自我对弈 | 保持重开、换图、自动切图和退出 |
| `src/training_loop.py` | 较早训练流程与兼容测试 | 正式训练优先 `train-safe`，不要扩展此入口绕开事务机制 |

关键兼容常量：

- `src/sensors.py::CURRENT_SENSOR_VERSION`
- `src/resilient_training.py::STATE_VERSION`
- `src/checkpoint_io.py::MANIFEST_VERSION`
- `src/evaluation_suites.py::SELECTION_SEED`
- `src/evaluation_suites.py::FINAL_TEST_SEED`

如果传感器输入数量或语义变化，需要同时检查 `config/neat_config.txt`、旧 champion 兼容路径、controller、manifest 元数据和相关测试。不要为了恢复旧 run 而伪造版本号。

## 6. 训练产物和事务语义

每个训练使用独立目录：

```text
runs/<run-id>/
├── manifest.json
├── training_state.pkl
├── .training.lock
├── generations/
│   ├── initial-<transaction>/
│   └── 000000-<transaction>/
│       ├── chaser_gen0.pkl
│       ├── runner_gen0.pkl
│       ├── chaser_final.pkl
│       ├── runner_final.pkl
│       ├── chaser_navigation_anchor.pkl
│       ├── runner_navigation_anchor.pkl
│       ├── runner_self_genN.pkl
│       ├── runner_route_genN.pkl
│       ├── runner_route_balanced_genN.pkl
│       ├── mazes.pkl
│       ├── state.pkl
│       └── generation_manifest.json
├── metadata/selection.json
├── metadata/training-attempts/
├── metadata/selection-work-v30/candidate-protocol-5/
└── evaluations/final.json
```

每个文件先写同目录临时文件，执行文件 `fsync`，原子替换后再同步目录。代目录一旦被根 manifest 引用就视为不可变。只有当前代所有文件和 generation manifest 都完成，才能更新状态镜像并最后提交根 manifest 的 `next_generation`。

崩溃可能留下未被引用的事务目录，它们可用于取证，但不能当作已提交代加载。不要用“选择最新目录名”的方式恢复。

## 7. 安全训练操作

### 新建训练

使用唯一 run id；日期、目的和实验编号应体现在名称中：

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260719 --fresh --run-id exp-random-regression-20260719-v1 train-safe 3
```

`--fresh` 不允许覆盖已有同名目录。如果命令因目录已存在失败，应换一个 run id，不得删除原目录。

### 恢复训练

目标参数是“总目标代数”，不是“再训练多少代”。恢复时不要传 seed：

```powershell
.\venv\Scripts\python.exe .\main.py --run-id exp-random-regression-20260719-v1 train-safe 40
```

如果已经完成 40 代，此命令应提示完成并保持所有文件哈希不变。

### 自定义 state 路径

自定义 state 会把模型、地图、manifest、元数据与评估全部放在 state 文件的父目录下：

```powershell
.\venv\Scripts\python.exe .\main.py --seed 7 --fresh --state-path "F:\training\experiment-a\state.pkl" train-safe 3
.\venv\Scripts\python.exe .\main.py --state-path "F:\training\experiment-a\state.pkl" train-safe 20
```

不要同时让两个进程写同一个训练根目录。排他锁应让第二个进程立即失败。

## 8. Checkpoint 选择和可信评估

完成训练后，先在选择集上对所有完整代进行联合选择：

```powershell
.\venv\Scripts\python.exe .\main.py --run-id <new-run-id> select-best 24
```

schema v2 的 selection 只在 runner 生存区间、连续受阻、墙事件、ABAB、恢复依赖、恢复时长和 chaser 对 random 回归全部达标时冻结。candidate protocol 5 对每代预声明 8 个同代组合：普通 champion / navigation-anchor chaser 分别配合 runner champion、self、route 和 balanced-route specialist；所有来源必须是该代独立提交并带 checksum 的文件，同代相同来源 SHA 可 canonical 去重但不得跨代复用。suite v30 门要求 self-play 与 route-greedy 生存均为 25%–50%、ABAB 不超过 10%，其余导航与 random 回归门保持严格。基线和每个候选由一次性 worker 评估，原子结果位于版本化 `metadata/selection-work-v30/candidate-protocol-5/`。没有通过候选时只保留该版本 work root 下的 immutable diagnostics，不得手工写 `selection.json`。

开发期间可使用 `evaluate` 或 `evaluate-best` 检查选择集表现，但这些结果不能被称为最终泛化性能。

安全门和行为门都通过、选择决策冻结后，才能运行一次最终测试：

```powershell
.\venv\Scripts\python.exe .\main.py --run-id <new-run-id> evaluate-final 48
```

最终测试至少 48 张地图，包括 corridor、rooms、sparse、随机出生点、镜像和交换出生点。报告应同时包含：

- 选中模型 self-play；
- stationary、random、route-greedy；
- 旧 final、旧 best；
- 历史 champion；
- chaser 与 runner 两侧的墙体、停滞、访问和路线指标。

如果最终结果不达标，不得在同一最终测试集上反复调参。应记录失败，定义新的开发/选择实验；需要再次做最终判断时建立新的、此前未查看的测试 suite 和版本化 seed。

## 9. Play 与 Watch

使用当前冻结的 gen24 同代组合：

```powershell
.\venv\Scripts\python.exe .\main.py --run-id runner-hof-topology-formal-20260811-v1 play chaser
.\venv\Scripts\python.exe .\main.py --run-id runner-hof-topology-formal-20260811-v1 play runner
.\venv\Scripts\python.exe .\main.py --run-id runner-hof-topology-formal-20260811-v1 watch
```

- `play chaser`：人控制红色追捕者，AI 控制蓝色逃跑者；
- `play runner`：人控制蓝色逃跑者，AI 控制红色追捕者；
- 方向键或 WASD 移动；
- 最后按下方向优先，保留 6 帧转弯缓冲；首选受阻时尝试仍按住的最近合法方向；
- Esc 或关闭窗口退出；
- watch 中 `R` 重开当前地图，`N` 切换下一张；
- play/watch 中 `F3` 切换导航诊断层；
- play 使用固定 12 图 demo suite 的第一张；watch 循环全部 12 张，每局结束后自动切图。

GUI 修改后必须运行自动测试并检查无残留进程。真实窗口、按键和人工对局只作可选诊断；用户已取消人工验收，不得把它们设为发布硬门，也不得把脚本化窗口操作描述成人工平衡结论。

## 10. 测试和发布门禁

### 按模块运行直接测试

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py
.\venv\Scripts\python.exe -m pytest -q tests\test_resilient_training.py
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_selection.py
.\venv\Scripts\python.exe -m pytest -q tests\test_performance_eval.py
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_controller.py
```

### 完整门禁

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests
git diff --check
git status --short --branch
```

测试数量允许增长，不要把“恰好 75 个测试”写成断言。要求是根目录完整 pytest 全部通过。

高风险修改必须覆盖下列语义：

- 未指定 seed 的恢复继承旧 seed；
- 已完成训练 no-op；
- `--fresh` 不覆盖；
- 配置、state、sensor、NEAT 和 manifest 版本不兼容；
- 并发锁；
- worker 异常、超时和原生退出；
- champion/state/mazes 的原子写入；
- checksum 损坏和恶意/不兼容 pickle 拒绝；
- 半写代恢复到最后完整代；
- gen0/gen1 genome 变化；
- final 等于最后已评估 champion；
- 训练、选择、最终 suite 不相交；
- 最终评估报告拒绝覆盖。

基础 CI 位于 `.github/workflows/ci.yml`，使用 Python 3.12 执行完整 pytest 和 compileall。

## 11. 标准改进流程

后续 AI 接到非小型修改时按以下顺序执行：

1. 运行 `git status`，确认分支和用户已有改动。
2. 阅读本文、相关源文件、直接测试、基线 JSON 和最近报告。
3. 复现问题并记录修改前可复现结果；诊断任务先给证据，不先猜原因。
4. 制订有边界的计划，明确不变量、风险和验收指标。
5. 优先补失败测试，再做最小实现。
6. 运行相关直接测试，再运行完整门禁。
7. 做新的 3 代 fresh 冒烟训练，并模拟中断与恢复。
8. 检查 manifest、checksum、临时文件、genome 变化和 final 语义。
9. 行为修改先用训练集和选择集迭代；不得提前查看新最终测试。
10. 安全门与行为门通过后，才运行足够代数的正式新训练。
11. 同代联合选择完成后，冻结选择，再进行一次全新 held-out 最终评估。
12. 报告所有改善和回归，列出命令、结果、产物、剩余风险与工作区状态。
13. 只有用户明确要求发布时才提交并推送；提交前重新运行门禁并确认提交范围。

不要因为长训练发生一次 worker 崩溃就删除 run 或重头训练；supervisor 应从最后完整代继续。如果失败超过重试上限，应保留现场、记录退出码/日志并暂停诊断。

## 12. 常见修改的最小检查集

### 修改传感器、waypoint 或合法动作

- 阅读 `sensors.py`、`controller.py`、`game_env.py`；
- 检查 BFS 按目标缓存，不要恢复平方级全源路线表；
- 验证常见路线距离不会全部裁剪为 1.0；
- 更新/评估 sensor 兼容版本；
- 运行 sensors、controller、game_env、evaluator 和 performance tests；
- 报告撞墙率、停滞率、访问格数和路线进展。

### 修改奖励或对手池

- 保持奖励有界；
- 保留当代 self-play、Hall of Fame 和脚本基线；
- 防止只针对单一对手过拟合；
- 除 self-play 外至少检查 stationary、random、route-greedy 和历史 champion；
- 特别检查当前已知的 `chaser_vs_random` 回归。

### 修改 checkpoint 或恢复逻辑

- 先阅读 `checkpoint_io.py`、`run_layout.py`、`resilient_training.py`；
- 测试每一个可能崩溃的提交边界；
- 确保根 manifest 始终最后写；
- 不得对 pickle 先反序列化再验证 checksum；
- 不得根据目录修改时间猜测最新完整代；
- Windows 和 CI/Linux 两种锁与 fsync 语义都要考虑。

### 修改地图或评估

- 验证地图连通、出生点合法；
- 保存并比较 maze fingerprint；
- 保证训练/选择/final seed 与指纹隔离；
- 不覆盖旧 final 报告；
- schema 变化要有直接测试和迁移/拒绝策略。

### 修改 UI

- 运行自动测试；
- 可选诊断 play chaser、play runner、watch；不作为发布硬门；
- 自动测试覆盖按键缓冲、R/N、自动切图、Esc/关窗语义；真实窗口操作只能按实际观察结果报告；
- 检查 pygame 进程没有残留。

## 13. 随机对象损坏与 access violation

本机曾出现 `python.exe` access violation 和“对象随机变成不可能类型”的故障，例如字符串、deque 或迭代器表现成其他类型。故障曾跨 Anaconda Python 3.12.7 与官方 CPython 3.14.0 出现，崩溃行不固定。因此：

- 不要仅凭 faulthandler 最后一行就认定某一行纯 Python 是根因；
- 当前仓库已经通过每代一次性 worker、Windows 错误弹窗抑制、首轮 300 秒/超时重试 600 秒、跨 supervisor 持久的最多 8 次同代预算、启动 gate、kill-on-close Job Object、不可覆盖 attempt 证据、排他锁和事务 checkpoint 限制损害；
- 这些措施保证训练可恢复，但不等于修复了底层随机内存破坏；
- 未发现有效 Python WER dump、WHEA 或内存诊断证据时，不得声称已经定位或根治；
- 软件侧继续修改前，先保存完整退出码、stderr、faulthandler 和最后完整 manifest；
- 系统级诊断应在用户授权后进行：重新核对准确机型的官方 BIOS、恢复默认电压/关闭降压超频、运行多轮内存测试、启用完整 Python crash dump、使用纯 Python 压测和 Windows 干净启动排除注入软件；
- BIOS、驱动、注册表和硬件压力测试属于系统变更或高风险操作，未经用户明确授权不得执行。

若只是训练 worker 单次退出，而 manifest 和 checksum 都完整，应从最后完整代恢复，不得覆盖 run。若多个 Python 版本的纯 Python 压测仍随机损坏，应把问题归入系统/硬件稳定性分支，而不是继续无边界修改游戏逻辑。

## 14. 当前技术债和后续优先级

1. 当前冻结模型是 `runner-hof-topology-formal-20260811-v1` gen24 的 `navigation-anchor-chaser-balanced-route-runner`；suite v30 selection 与 final 已完成，不得据 final 调参或重跑 seed `2026080273`。
2. 用户已取消人工验收；不再以物理键盘或 20 局人工对战阻塞发布。GUI 证据仍可用于诊断，但不能替代自动化行为门。
3. v27 final 的 self-play runner 生存为 22.9%，比当前简化门下限 25% 少一局；route-greedy 生存 50%、random 捕获 100%、self-play blocked30/wall event 为 0。后续若继续优化，必须把 self-play 泛化回退与 route/navigation 改善同时报告。
4. access violation 仍需系统层证据才能根治；仓库侧只是通过一次性 worker、启动 gate、Job Object、持久 attempt 证据、checksum 和原子 manifest 可靠隔离与恢复。v30 selection 的多次原生退出是最新证据。
5. 如果 final 后仍要继续行为调参，必须新建 development/selection/final suite 版本与 fresh run；suite v30 final 已泄漏，不能再用于模型选择。
6. `runs/` 是本地忽略目录。需要长期保存训练证据时，使用 `tools/archive_run.ps1` 归档（zip + 逐文件 SHA-256 清单 + zip 自身 sidecar），默认输出到被忽略的 `archives/`；已实测归档/校验/篡改检测和"无 manifest 拒绝"路径。不要把大型 pickle 随意提交到 Git。

## 15. 后续 AI 的交付格式

完成改进或修复时，最终回复至少包含：

- 根因或实现结论；
- 修改文件清单；
- 执行过的测试、训练和评估命令及结果；
- 修改前后独立指标对比，包括回归；
- checkpoint/run id、选中代数和最终报告位置；
- 剩余风险，尤其是 access violation 是否只是被隔离；
- Git 分支、提交、推送状态；
- 工作区是否干净。

如果某项未实际执行，应明确写“未执行”及原因，不能把建议、模拟结果或训练 fitness 描述成已经验证的事实。
