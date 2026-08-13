# 2026-08-13 导航与 Runner v30 选择及最终评估

## 结论

`runner-hof-topology-formal-20260811-v1` 已完成 40 代训练、suite v30 的
24 图 selection 和唯一一次 48 图 final。selection 冻结同一代 gen24 的
`navigation-anchor-chaser-balanced-route-runner`：chaser 来自该代独立的
`chaser_navigation_anchor`，runner 来自该代
`runner_balanced_route_champion`；两个来源 SHA-256 均与 generation manifest
逐字匹配，没有跨代拼接或改写 checkpoint。

这次把用户要求的“均衡挑战”改为更容易且可量化的选择门：self-play 与
route-greedy runner 生存率均为 25%–50%，ABAB 事件率上限为 10%；blocked30、
墙事件、恢复依赖、恢复时长和 random-runner 回归门保持不变。由于 v28/v29
结果已被查看后才调整门槛，它们只保留为开发证据；真正冻结使用此前未查看的
suite v30。

选择集通过，但 final 的 self-play runner 生存率为 22.9%（11/48），比 25%
下限少一局，说明该指标存在小幅泛化回退。final 同时确认路线逃生与导航质量取得
实质改善：runner 对 route-greedy 生存率为 50%，chaser 对 random 捕获率为 100%，
self-play 两侧 blocked30 与 wall event 都为 0。final 已按规则保存，不会据此调参或
重跑。

## 版本与冻结产物

- `STATE_VERSION=9`
- sensor：`projected-threat-suppression-policy-v27`，20 输入、5 输出
- maze：`comfortable-routes-v2`
- chaser / runner 速度：`5.0 / 4.25`
- candidate protocol：5，共 8 个显式同代逻辑组合，同代按来源 SHA 去重
- HOF 存储：`fitness-neutral-allocation-light-phenotype-v1`
- runner HOF 对局：`single-historical-chaser-two-mazes-v1`
- runner HOF 地图：`rotating-complementary-training-topologies-v1`
- behavior config SHA-256：
  `2ddcdffc0684c7ce6d705dc439c35154190ce5af5a5e65ff5cbd68034ad64a4b`
- 正式 run：`runs/runner-hof-topology-formal-20260811-v1/`
- 训练 seed：`2026080256`
- 根 manifest：`generation=39`、`next_generation=40`
- 根 manifest SHA-256：
  `8D158B74C94625943D7B839D6612639F6E8D78E114655D8328A9BC36CCDC3ACD`
- selection：suite 30，seed `2026080272`，24 图，gen24
- selection SHA-256：
  `F42156154AC5C9A953B13E968CEC72EE6C7051B82F42BB7E728980A2060C53A1`
- selection diagnostics SHA-256：
  `9E5A1039540EC1F6089E7D4EEF697343A7599F6441A820C466BCDEEC40864779`
- final：suite 30，seed `2026080273`，48 图
- final SHA-256：
  `BE03E6D840702E209392C34DDE7EC099FFD8B85631B48F8301A4663E0CF811D6`

旧 final 保持不变：

- `formal-20260716-v3`：
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`
- `navigation-runner-anchor-selection-20260801-v1`：
  `51A117699497E7A18EE331C07319CC8AF9E57989E9477400E984D1CCD54559C2`

## 选择门的调整与数据隔离

最初 45%–65% self-play 与 5% ABAB 门在 40 代正式训练上没有产生合格候选。
按用户要求降低目标难度后，执行了两次严格版本化调整：

1. v29 把 self-play 生存区间改为 25%–50%，其余门不变；40 代、176 个
   canonical 候选仍无人通过。最接近的 gen25 只因 chaser ABAB 为 8.3%
   超过 5% 上限而失败。
2. v30 仅把 ABAB 上限改为 10%，其余门保持不变，并换用全新
   development/selection/final seeds `2026080271/72/73`。suite 指纹测试确认
   v30 与训练、demo、v25–v29 和已发布 final 均不重叠。

v30 共评估 176 个 canonical 候选，22 个通过全部硬门，分布在 14 个代。
最终按联合评分选中 gen24。

## 正式 selection v30

候选：`navigation-anchor-chaser-balanced-route-runner`

| 指标 | gen24 选择值 | v30 门槛 |
|---|---:|---:|
| self-play runner 生存率 | 29.2%（7/24） | 25%–50% |
| runner 对 route-greedy 生存率 | 50.0%（12/24） | 25%–50% |
| chaser 对 random 捕获率 | 100.0% | 正式 v3 同图 41.7%，最多回退 2pp |
| chaser / runner blocked30 | 0% / 0% | 均为 0% |
| chaser / runner wall event | 0% / 0% | 均不超过 5% |
| chaser / runner ABAB | 4.2% / 0% | 均不超过 10% |
| chaser / runner recovery 依赖 | 4.2% / 0% | 均不超过 10% |
| chaser / runner最大 recovery | 2 / 0 帧 | 均不超过 20 帧 |

selection 期间 4 个一次性评估 worker 发生 `0xC0000005`，另有 2 个 Python
exit 1；失败项均未提交并由 worker supervisor 成功重试。selection JSON、来源
checksum 和 diagnostics 完整，原生不稳定性仍只是隔离，未根治。

## 唯一一次 final v30

| 模型与场景 | 捕获率 | runner 生存率 | 平均帧 | chaser / runner wall rate |
|---|---:|---:|---:|---:|
| v30 选中模型 self-play | 77.1% | 22.9% | 463.1 | 0.0% / 2.6% |
| route-greedy vs v30 runner | 50.0% | 50.0% | 609.3 | 0.0% / 2.4% |
| v30 chaser vs random | 100.0% | 0.0% | 161.3 | 0.0% / 0.0% |
| 旧 final self-play | 8.3% | 91.7% | 833.1 | 73.4% / 74.6% |
| route-greedy vs 旧 final runner | 100.0% | 0.0% | 160.6 | 0.0% / 63.8% |
| 旧 final chaser vs random | 16.7% | 83.3% | 790.9 | 68.9% / 0.0% |
| 旧 best self-play | 50.0% | 50.0% | 570.6 | 7.9% / 76.6% |
| route-greedy vs 旧 best runner | 100.0% | 0.0% | 147.6 | 0.0% / 75.6% |
| 旧 best chaser vs random | 50.0% | 50.0% | 573.1 | 2.9% / 0.0% |

选中模型的 final 导航事件：

| 场景 | C / R blocked30 | C / R ABAB | C / R recovery 依赖 | C / R 最大 recovery |
|---|---:|---:|---:|---:|
| self-play | 0% / 0% | 2.1% / 8.3% | 2.1% / 8.3% | 2 / 3 帧 |
| route-greedy vs runner | 0% / 0% | 0% / 6.2% | 0% / 6.2% | 0 / 3 帧 |
| chaser vs random | 0% / 0% | 6.2% / 0% | 6.2% / 0% | 2 / 0 帧 |

与旧模型相比，新 runner 不再靠长时间撞墙获得表面上的 self-play 生存；路线基线
生存从 0 提升到 50%，而 self-play 的 22.9% 说明当前模型仍偏向“可抓但能逃”，
没有达到 selection 所预期的最低 25% 泛化水平。该回归被保留在一次性报告中。

## 实现范围

本目标在源码中完成的主要范围包括：

- `src/maze.py`、`src/human_input.py`：双格门洞、舒适连通与最后按下方向优先的
  6 帧转弯缓冲；
- `src/navigation_guard.py`、`src/game_env.py`、`src/renderer.py`：连续非法/受阻/
  无进展/ABAB 诊断、有界恢复和 F3 调试层；
- `src/sensors.py`、`src/controller.py`：20 维 v27 威胁投影观察、旧版本只读兼容与
  原始 attempted-wall 遥测；
- `src/neat_evaluator.py`、`src/resilient_training.py`：900 帧 runner 对抗压力、
  HOF 表型去重、runner HOF 拓扑轮换以及 self/route/balanced 专项候选；
- `src/checkpoint_io.py`、`src/checkpoint_selection.py`、`src/performance_eval.py`：
  protocol 5、同代来源哈希、不可变 selection/final、版本化 diagnostics 与硬门；
- `src/behavior_config.py`、`src/evaluation_suites.py`：完整行为哈希和隔离的 suite v30；
- `src/resilient_training.py`：每 attempt 不可覆盖证据、Windows worker gate、
  Job Object 进程树隔离、持久重试预算和 manifest 提交后核验；
- 对应测试覆盖地图、输入、传感器、导航、训练、事务、兼容、选择和 final 语义。

## 训练与事务证据

- 正式 run 的 40 个已提交代无缺代；既有完整性审计对 434 个 manifest 声明
  payload 重算 SHA-256，全部匹配。
- gen39 的 generation manifest SHA-256 为
  `ac425c586a368a677a65c9752710e7955bb810570d6c80977ef76c9856210212`。
- 根 `training_state.pkl` 与 gen39 `state.pkl` 字节一致，SHA-256 均为
  `C879A828374FA1A5DAF678E30A9C54581B1C88F1BF70BA10D47A13E37770602C`。
- 两侧每代 `final=champion`；runner self、route、balanced-route 专项文件不替代
  普通 final，也不改变 HOF 或繁殖状态。
- selection 冻结的两个实际 pickle、gen24 generation manifest 和 selection JSON
  三方 SHA-256 再次核对一致。
- 唯一未引用的 `.000001.6c22bc6b30f84843b7714631a91ccdf5.tmp` 是旧 gen1
  取证目录；根 manifest 不引用它，恢复不会加载它，按取证要求原样保留。

## 验证

执行并通过：

```powershell
.\venv\Scripts\python.exe -m pytest -q
# 286 passed in 54.66s

.\venv\Scripts\python.exe -m pip check
# No broken requirements found.

.\venv\Scripts\python.exe -m compileall -q main.py config src tests
git diff --check
```

此前同一地图语义已对 corridor/rooms/sparse 各扫描 1000 个 seed，共 3000 个
布局；全部满足连通、合法出生、双格显式门洞和舒适路线。人工验收已由用户取消，
因此没有把物理键盘或 20 局人追 runner 作为发布门；自动 UI/控制语义测试仍保留。

## 剩余风险与发布状态

- final self-play runner 生存率 22.9%，未达到 v30 选择门 25% 下限；不得重跑
  seed `2026080273`，也不得继续用这套 final 调参。
- `python.exe` 的随机 access violation 与不可能对象状态仍未定位或根治。训练、
  selection 与 checkpoint 已能隔离未提交 worker，但这不是系统稳定性修复。
- 保留正式 run 中未被 manifest 引用的 gen1 取证临时目录，不删除、不加载。
- 分支：`things2`；未提交、未推送。
- 工作区包含本目标的长期源码、测试、计划和报告改动，因此不是干净工作区。
- `runs/` 是本地忽略产物；需要长期保存时应另做明确归档，不能随意提交大型 pickle。
