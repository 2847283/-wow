# 2026-07-19 AI 导航与 Runner v4 实施、训练和选择报告

## 结论

导航、地图、输入、v4 传感器、事务兼容和 schema v2 已完成实现，代码门禁与 3000 个正式规模地图样本均通过。新的 40 代训练 `navigation-runner-20260719-v1` 完整提交，且 access violation 仍被一次性 worker 和原子 manifest 限制在未提交代。

这轮模型没有通过 selection v2。40 个同代 chaser/runner 组合中，`blocked_30` 与恢复时长门全部通过，但没有一代通过 ABAB 门或恢复依赖门；只有一代通过墙事件门。因此没有写入 `metadata/selection.json`，没有运行 final v2，也没有进入 runner 速度 4.25 的 v2 分支。速度分支的前置条件是“导航门已通过但 runner 生存低于 25%”，本轮不满足。

当前结果证明保护层能在 20 帧内结束恢复，并消除了连续 30 帧实际受阻的局；它没有证明网络已经学会不依赖保护层。底层随机内存破坏仍只是隔离和恢复，未定位、未根治。

## 实现范围

- 新增状态化 `NavigationGuard`：连续非法请求、连续实际受阻、无目标进展、ABAB、有限恢复、冷却、诊断快照和有界训练惩罚。
- 训练、评估、play、watch 共用相同 guard；网络原始请求与 attempted-wall 遥测保留；脚本策略不被 guard 改写。
- play/watch 新增 F3 导航调试层；人类输入改为最后按下方向优先、6 帧转弯缓冲和最近合法的仍按住方向回退。
- corridor/rooms 显式门洞至少两格；新增舒适连通分量与同分量随机出生；sparse 拒绝没有舒适路线的布局。
- 传感器升级为 `runner-tactical-gain-v4` 的 11 维观察；runner 使用半径 8 的短期前沿目标并优先排除叶节点。
- 训练保留 self-play、Hall of Fame、stationary、route-greedy，并加入逐代轮换的 seeded-random runner。
- `STATE_VERSION=9`、`MAZE_VERSION=comfortable-routes-v2`；manifest 写入 `behavior_config_sha256`，新语义拒绝恢复旧 run。
- 旧 v3/legacy 观察仍按 7 维生成，控制器为新 11 输入接口补零；旧 run 只读可 play/watch/evaluate。
- selection/final schema v2 增加连续导航事件和恢复依赖指标。selection 必须同代且通过全部硬门；final 只接受已冻结的合格 selection。
- selection 同样改为每个基线/代一次性 worker、原子进度和最多 8 次重试，避免本机原生故障让已完成的 24 图评估全部丢失。

## 测试与地图门禁

执行结果：

```text
.\venv\Scripts\python.exe -m pytest -q
105 passed in 8.83s

.\venv\Scripts\python.exe -m pip check
No broken requirements found.

.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
passed

git diff --check
passed（仅 Git 的 LF -> CRLF 提示）
```

正式训练前使用 `tools/validate_mazes.py` 对 corridor、rooms、sparse 各扫描 1000 个 seed，共 3000 个布局；全部通过连通、出生合法、双格显式门洞和舒适路线检查。

## 3 代 fresh 冒烟与事务验证

命令：

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260719 --fresh --run-id nav-runner-smoke-20260719-v1 train-safe 3
.\venv\Scripts\python.exe .\main.py --run-id nav-runner-smoke-20260719-v1 train-safe 3
```

验证结果：

- 首次运行在未提交 gen0 时人为中断；根 manifest 保持 `generation=-1`、`next_generation=0`。
- 第二个并发写进程立即收到 `TrainingLockedError`。
- 不传 seed 恢复后继承 `20260719`，完成 gen0-gen2。
- gen2 首次 worker 以 `0xC0000005` 退出，supervisor 只重试未提交 gen2，随后成功。
- gen0 到 gen1 的 chaser 和 runner genome 哈希均变化。
- gen2 的 `*_final.pkl` 与该代 champion 哈希相同；没有 `.tmp`。
- 已完成目标再次运行是 no-op；树指纹前后同为 `cfc198224e56543302da79eee2a676e08426e2c0a56182ab442682ed438828a2`。

## 开发集检查

在开发 seed `2026071901` 的 24 张地图上，正式 v3 第31代的 runner 对 route-greedy 生存为 0/24；3 代 smoke 中 gen0 一度达到 8/24（33.3%），但墙事件与恢复依赖为 90%-100% 量级。它说明 runner 生存目标在新观察下可到达，也同时说明不能用生存率掩盖导航依赖，因此继续执行了正式训练而未把 smoke 当作候选。

## 40 代正式训练

命令：

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260719 --fresh --run-id navigation-runner-20260719-v1 train-safe 40
```

最终 manifest：

```text
run_id: navigation-runner-20260719-v1
generation: 39
next_generation: 40
seed: 20260719
state_version: 9
sensor_version: runner-tactical-gain-v4
maze_version: comfortable-routes-v2
behavior_config_sha256: e3e164d04f37c6be63f9e41ed500d1aac1f75ab284be3d0224a2ac70d2a44d1b
```

训练期间 gen0、gen7、gen18、gen32、gen36 出现过 access violation、`Square.move returned NULL` 或不可能类型错误。它们都发生在未提交 worker 中并在重试后继续；40 个 generation manifest 最终完整。gen0 到 gen1 双角色 genome 均变化，gen39 final 与 champion 一致，无临时文件。40 代完成后的 no-op 树指纹保持 `32a4011c67a9eaadaf92978207c6c98f7cee67d274ff88d94b745b86ecfad091`。

## Selection v2

命令：

```powershell
.\venv\Scripts\python.exe .\main.py --run-id navigation-runner-20260719-v1 --seed 2026071902 select-best 24
```

最初的单进程选择在 gen20 后异常退出；第二次在 NEAT 网络激活时出现不可能的 `dict * float` 类型损坏。加入一次性选择 worker 后，40 代与正式 v3 基线均完整评估并原子保存。诊断报告位于：

```text
runs/navigation-runner-20260719-v1/metadata/selection-diagnostics.json
```

各硬门通过代数：

| 硬门 | 通过代数 / 40 |
|---|---:|
| runner 对 route-greedy 生存 25%-50% | 8 |
| self-play runner 生存 45%-65% | 6 |
| 两侧连续实际受阻 30 帧为 0 | 40 |
| 墙事件率 <= 5% | 1 |
| ABAB 事件率 <= 5% | 0 |
| 恢复依赖率 <= 10% | 0 |
| 单次恢复 <= 20 帧 | 40 |
| chaser 对 random 回归不超过 2pp | 32 |

gen39 同时通过 runner 两项生存门和 random 回归门，是最接近目标语义的代表代，但仍失败于三项导航门：

| 指标 | 正式 v3 第31代 | 新 gen39 | 门槛 |
|---|---:|---:|---:|
| runner 对 route-greedy 生存 | 0.0% | 45.8% | 25%-50% |
| self-play runner 生存 | 20.8% | 45.8% | 45%-65% |
| chaser 对 random 捕获 | 70.8% | 100.0% | 不低于 68.8% |
| chaser 墙事件率（最坏对局组） | 0.0% | 25.0% | <= 5% |
| runner 墙事件率（最坏对局组） | 0.0% | 0.0% | <= 5% |
| chaser ABAB 事件率（最坏对局组） | 37.5% | 66.7% | <= 5% |
| runner ABAB 事件率（最坏对局组） | 0.0% | 75.0% | <= 5% |
| chaser 恢复依赖率（最坏对局组） | 79.2% | 91.7% | <= 10% |
| runner 恢复依赖率（最坏对局组） | 79.2% | 91.7% | <= 10% |
| 两侧连续实际受阻 30 帧局率 | 0.0% | 0.0% | 0% |
| 最大恢复时长 | chaser 7 / runner 3 帧 | chaser 6 / runner 3 帧 | <= 20 |

这不是“runner 太慢但导航已合格”的结果，所以没有启动速度 4.25 的 `navigation-runner-20260719-v2`。`metadata/selection.json` 不存在，`evaluations/final.json` 不存在；final seed `2026071903` 从未查看。

## GUI 验证状态

自动循环使用正式 v3 已选模型真实执行了 watch，连续记录自动切换的迷宫结果（例如 494、212、129 帧捕获），说明非 dummy 的 pygame 循环能够运行。当前 Codex 执行桌面无法返回该 SDL 窗口：Python 进程的 `MainWindowHandle=0`，Computer Use 的 `list_windows` 中没有 pygame，系统截图也以 `The handle is invalid` 失败。因此以下人工门禁未声称完成：窗口可见、F3、R/N、短按/长按转弯、Esc/关窗退出码 0、12 张演示地图和 20 局人追 runner。测试进程已全部关闭，无残留 Python 进程。

## 受保护产物与 Git 状态

- 未删除、移动或覆盖任何旧 checkpoint、旧 run、selection 或 final。
- `runs/formal-20260716-v3/evaluations/final.json` 的 SHA-256 仍为 `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`。
- `checkpoints/` 仍为 247 个文件；所有受保护旧目录的最新文件时间仍停留在 2026-07-15 或 2026-07-16，没有 2026-07-19 写入。
- 工作分支为 `things2`；本轮未 commit、未 push。
- 工作区包含本轮源码、测试、文档改动以及用户原有的未跟踪 `AGENTS.md`；没有覆盖无关改动。

## 后续边界

不能复用 selection seed `2026071902` 调整策略。若继续解决导航依赖，应在新的开发 suite 上查明网络为何反复形成 ABAB/依赖 guard，版本化新的 selection seed，并使用新的 fresh run；旧 selection 诊断只能作为本轮冻结失败证据。final seed `2026071903` 仍未泄漏，但只有新的合格 selection 冻结后才能运行。
