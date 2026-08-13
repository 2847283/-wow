# 2026-07-22 导航与 Runner v11 正式训练暂停报告

## 暂停结论

本轮已完成当前行为配置的完整门禁、fresh 事务冒烟、40 代 fresh 正式训练、训练产物审计，以及开发集 40 代全扫。正式训练产物已安全保存，但没有任何一代达到进入 selection 的开发门，因此本轮在 selection 之前暂停：

- 未使用 selection seed `2026072306`；
- 未创建 `metadata/selection.json` 或 `metadata/selection-diagnostics.json`；
- 未启动 runner 速度 4.25 分支，因为导航门没有通过；
- 未运行或查看 final seed `2026071903`；
- 当前可用冻结模型仍是 `formal-20260716-v3` 第 31 代。

## 当前行为边界

| 项目 | 值 |
|---|---|
| state | `STATE_VERSION=9` |
| maze | `comfortable-routes-v2` |
| sensor / neural policy | `nonstationary-policy-v11` |
| NavigationGuard | `goal-change-progress-v4` |
| behavior config SHA-256 | `e26a7e883d3d482dd71ed9482b7edcf3b6ce8bf6db00f6c6715c785f8bcfb8ea` |
| chaser speed | `5.0` |
| runner speed | `4.0` |
| development seed | `2026072305` |
| reserved selection seed | `2026072306`（未使用） |
| reserved final seed | `2026071903`（未使用） |

`NavigationGuard` 现在会在角色导航目标改变时重置无进展距离参照，避免比较不同目标的路线距离。直接测试已覆盖这个语义。对既有 v11 第 7 代回放显示，该修复没有降低其恢复率，因此它是正确的边界修复，但不是本轮高恢复依赖的主因。

## 测试与冒烟

当前源码门禁：

```text
python -m pytest -q                         119 passed
python -m pip check                         No broken requirements found
python -m compileall -q main.py config src tests
git diff --check                            passed（仅换行提示）
```

同配置事务冒烟：

```text
runs/navigation-runner-nonstationary-guard-v4-smoke-20260722-v1/
seed=20260722
generation=2
next_generation=3
```

冒烟审计结果：

- 3/3 代 checksum 均可加载；
- gen0 到 gen1 的 chaser 与 runner genome 均发生变化；
- 根 final 与第 2 代 champion 哈希一致；
- 已完成 run 再次执行 `train-safe 3` 为 no-op，27 个文件哈希完全不变；
- 没有 `.tmp` 或 `.partial` 残留；
- 第 2 代 worker 首次发生 Windows access violation（退出码 `3221225477`），监督器只重试未提交代后成功。该故障仍是被事务机制隔离，未被定位或根治。

## 正式训练产物

```text
runs/navigation-runner-nonstationary-guard-v4-20260722-v1/
seed=20260722
generation=39
next_generation=40
```

训练和产物审计结果：

- 40 代完成；正式 run 的 stderr 为空，没有 worker 重试；
- 40/40 代通过 manifest 与 checksum 加载；
- gen0 到 gen1 的 chaser 与 runner genome 均发生变化；
- `chaser_final` / `runner_final` 分别与第 39 代同侧 champion 哈希一致；
- 再次执行 `train-safe 40` 为 no-op，286 个文件哈希完全不变；
- 没有临时文件、selection 或 final 产物；
- 旧正式 final 哈希保持：`F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`。

训练日志位于：

```text
reports/training-logs/navigation-runner-nonstationary-guard-v4-20260722-v1.stdout.log
reports/training-logs/navigation-runner-nonstationary-guard-v4-20260722-v1.stderr.log
```

## 开发集全代结果

使用开发 seed `2026072305`、24 张地图，对第 0–39 代逐代运行 `evaluate-run 24`。没有使用 selection 或 final 地图。

关键代如下：

| 代 | self-play runner 生存 | route-greedy 对 runner 生存 | self C/R 恢复依赖 | route R 恢复依赖 | 结论 |
|---:|---:|---:|---:|---:|---|
| 7 | 50.0% | 33.3% | 66.7% / 100.0% | 91.7% | 唯一同时进入两个生存区间，但严重依赖恢复 |
| 18 | 8.3% | 0.0% | 8.3% / 29.2% | 29.2% | 导航较好，但 runner 过弱 |
| 21 | 0.0% | 45.8% | 20.8% / 79.2% | 83.3% | route 生存合格，但 self-play 与导航失败 |
| 22 | 0.0% | 0.0% | 0.0% / 29.2% | 20.8% | 本轮最低一组 runner 恢复，仍远高于 10% 且无生存 |
| 30 | 58.3% | 0.0% | 70.8% / 58.3% | 58.3% | self-play 合格，但 route 与导航失败 |
| 39 | 0.0% | 0.0% | 0.0% / 54.2% | 41.7% | 最终代 chaser 很强，runner 不合格 |

全代结论：

- 只有第 7 代同时达到 self-play 45%–65% 与 route-greedy 25%–50% 的生存区间；
- 第 7 代的 self-play chaser 墙事件为 33.3%，两侧恢复依赖为 66.7% / 100%，route 场景 runner 恢复依赖为 91.7%；
- 没有一代把 runner 恢复依赖降到不超过 10%；
- 因此无需暴露 selection suite 就已经可以证明当前正式 run 不具备冻结资格。

## 剩余根因与下次入口

连续事件深诊断显示，当前主要失败模式不是实际碰撞，也不是网络请求停止动作，而是格内转弯失败：网络在格心选择横向动作，偏离格心后 waypoint 要求回中，角色在同一格内反复横摆，最终由 `no-route-progress` 恢复退出。v11 的非静止动作契约消除了长期原地动作，并曾把部分开发代的恢复依赖从接近 100% 降至约 20%–40%，但没有稳定进化到 10% 门槛以内。

下次继续时应从该诊断入手，先用 TDD 建立格心转弯序列回放和不掩盖 raw action 的指标，再比较以下有限方案：

1. 为当前 sensor 明确提供格心转弯/入格方向信息，使 waypoint 与方向增益在转弯帧不矛盾；
2. 若增加有限转向稳定器，必须单独记录并惩罚其依赖率，不能用它替代或隐藏网络原始请求；
3. 先做 fresh 冒烟和开发集验证；只有导航门通过后才建立新的 fresh 40 代 run；
4. `2026072306` 仍未使用，但行为语义再次变化时应版本化开发/selection suite，再决定是否保留或更换该 seed；
5. 导航门未通过，所以不得启动 4.25 速度分支或 final。

## Git 与人工门

- 分支：`things2`，基准提交仍为 `6edf0f0`；
- 本轮没有 commit 或 push；工作区包含本目标的未提交源码、测试、计划、报告和本地忽略训练产物；
- 真实 GUI 人工门与 20 局人追 runner 尚未完成；
- `AGENTS.md` 未按本轮暂停状态改写，因为用户要求只在整个目标结束后更新，而当前目标尚未验收完成。
