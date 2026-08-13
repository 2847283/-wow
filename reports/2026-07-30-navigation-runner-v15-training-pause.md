# 2026-07-30 导航与 Runner v15 十代训练暂停报告

## 暂停结论

按用户要求，本轮在 v15 fresh smoke 完成 10 代并保存后暂停。训练产物已完整提交并通过审计，但第 3–9 代尚未运行开发集评估，因此不能据训练 fitness 判断行为改进，也没有进入 selection、40 代正式训练、速度 4.25 分支或 final。

当前可用冻结模型仍是 `formal-20260716-v3` 第 31 代。

## 本轮结论

v12–v14 的诊断证明，runner 在同一格中心附近会产生原始动作振荡，但“请求 waypoint 反方向”本身不是坏行为：

- v14 gen2 在 route-greedy 场景的 runner 有 `793/4150` 帧请求 waypoint 反方向，并在 24/24 局依赖恢复；
- 纯 waypoint runner 在开发 seed `2026073005` 的 24 张图上 0/24 生存，平均约 399.7 帧被抓；
- 旧 v8 gen16 禁用 v14 错误触发后，在同一开发集对 route-greedy 为 20/24 生存，仅 3/24 runner 局依赖恢复；
- 该模型在 route-greedy 场景有 `8620/18477` 帧请求 waypoint 反方向，说明这些动作包含有效逃生战术，不能作为恢复条件或 fitness 惩罚。

因此 v15：

- 删除 waypoint 反向请求的恢复触发和 fitness 惩罚，保留原始计数诊断；
- 新 current sensor 为 `balanced-bipolar-policy-v12`，复用已验证的 v8 11 维双极 legality、稳定战术目标、入格方向和允许 action 0 的接口；
- 旧 v3–v11 仍按各自版本只读加载，旧 v11 继续使用不可停步契约；
- 保留 self-play、Hall of Fame、stationary、route-greedy、seeded-random；
- stationary 与 route-greedy 训练局改为每代各一张确定性轮换地图，降低脚本过拟合权重，把相对压力还给 current/Hall-of-Fame 神经对手；
- 保留每次恢复 20、封顶 100，以及振荡每帧 0.25、封顶 50；移除未在原验收方案中的二元 clean bonus。

旧 v8 gen16 的原生 v8 与强制 v15 current 诊断 matchup JSON 完全一致，证明新 current 没有暗改这套已知可导航观察接口。

## 当前行为边界

```text
STATE_VERSION=9
maze_version=comfortable-routes-v2
sensor_version=balanced-bipolar-policy-v12
NavigationGuard=subcell-telemetry-v8
suite_version=13
development_seed=2026073007
selection_seed=2026073008（未使用）
final_seed=2026071903（未使用）
CHASER_SPEED=5.0
RUNNER_SPEED=4.0
behavior_config_sha256=12476ce224c6db43dda9a9d82774e2281e028313356fd9f6382daa13c8c50a1b
```

## 自动门禁

实现后的完整门禁：

```text
pytest -q                                      129 passed
pip check                                      No broken requirements found
compileall -q main.py config src tests tools   passed
git diff --check                               passed（仅既有换行提示）
```

## 十代训练产物

```text
run: runs/navigation-runner-balanced-bipolar-smoke-20260730-v1/
seed: 20260730
generation: 9
next_generation: 10
committed generations: 10 (0..9)
```

审计结果：

- 10/10 generation manifest 与全部声明文件 checksum 匹配；
- chaser 与 runner 各有 10 个不同的代 champion 哈希；
- 每代 `*_final.pkl` 哈希等于该代对应 champion；
- 已完成 run 再执行 `train-safe 10` 为 no-op，76 个文件哈希无变化且无新增文件；
- 没有 `.tmp` 或 `.partial` 残留；
- 没有 `selection.json`、`selection-diagnostics.json` 或 `evaluations/final.json`；
- 旧正式 final SHA-256 保持
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`。

v15 前三代在开发 seed `2026073007` 上的行为快照：

| 代 | self-play runner 生存 | route runner 生存 | self C/R 恢复依赖 | route R 恢复依赖 | chaser 对 random 捕获 |
|---:|---:|---:|---:|---:|---:|
| 0 | 91.7% | 0.0% | 95.8% / 100.0% | 91.7% | 12.5% |
| 1 | 100.0% | 0.0% | 100.0% / 100.0% | 95.8% | 0.0% |
| 2 | 79.2% | 62.5% | 16.7% / 100.0% | 100.0% | 12.5% |

这些结果只证明第 2 代的两类 runner 生存开始同时上升；导航恢复依赖和追方 random 回归仍严重不合格。第 3–9 代尚未评估，不能宣称 10 代训练已经改善行为。

## 已隔离故障与未完成项

- v14 第 2 代首次 worker 曾发生一次 Windows access violation；manifest 保持在 gen1，清理后无 seed 恢复成功。该底层故障仍只是被事务 worker 隔离，未定位、未根治。
- v15 十代训练本身没有观察到 worker 重试。
- 未评估 v15 gen3–gen9；
- 未使用 suite v13 selection seed `2026073008`；
- 未建立 v15 40 代正式 run；
- 未运行或查看 final seed `2026071903`；
- 未运行真实 GUI 12 图门和 20 局人追 runner；
- 未更新 `AGENTS.md`，因为总目标尚未验收结束；
- 没有 commit 或 push，工作区保留本目标的未提交源码、测试、计划、报告和本地忽略训练产物。

## 下次继续入口

1. 先在开发 seed `2026073007` 上评估 v15 gen3–gen9，并对最有希望的代生成深诊断。
2. 要求自主导航与 runner 平衡同时改善；不得只根据训练 fitness 或单一 survival 指标启动正式训练。
3. 只有开发门有可信趋势，才创建新的唯一 fresh 40 代 run。
4. selection seed `2026073008` 只允许在合格正式 run 完成后使用一次。
5. 导航门未通过前不得启动 4.25；没有冻结 selection 前不得运行 final。
