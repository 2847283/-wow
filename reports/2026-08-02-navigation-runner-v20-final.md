# 2026-08-02 导航与 Runner v20 选择及最终评估

## 结论

`navigation-runner-anchor-selection-20260801-v1` 已完成 40 代训练、正式 selection v2 和唯一一次 final v2。正式选择冻结同一代 gen17 的 `navigation-anchor-chaser + runner-champion`；这两个模型都来自 gen17 的已提交事务，并由各自独立文件 SHA-256 校验，没有跨代拼接或改写 checkpoint。

最终 48 图结果显示 runner 对 route-greedy 生存率由旧模型的 0% 提升到 43.8%，self-play 生存率为 43.8%，新 chaser 对 seeded-random runner 捕获率为 100%。两侧连续实际受阻 30 帧的局数为 0；新模型仍有少量、但低于门槛的 ABAB 与 NavigationGuard 依赖。

## 版本与产物

- `STATE_VERSION=9`
- sensor：`nonbacktracking-gain-policy-v20`，19 输入、5 输出
- maze：`comfortable-routes-v2`
- initializer：`anchored-momentum-prior-v6`
- `behavior_config_sha256=90eed4f6b440e058a4b8cb4c70ea29b62e03c80daa3092a55200ea35cf9167ee`
- 正式 run：`runs/navigation-runner-anchor-selection-20260801-v1/`
- 训练 seed：`2026080144`
- selection：`metadata/selection.json`，seed `2026080136`，24 图
- final：`evaluations/final.json`，seed `2026071903`，48 图
- final SHA-256：`51A117699497E7A18EE331C07319CC8AF9E57989E9477400E984D1CCD54559C2`
- 旧 `formal-20260716-v3/evaluations/final.json` SHA-256 保持 `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`

## 正式 selection

选择器预先声明并逐代评估两个同代候选：

1. `champion-pair`：chaser champion + runner champion；
2. `navigation-anchor-chaser`：同代已评估的导航 anchor chaser + runner champion。

正式选择共运行 baseline 加 40×2 个一次性 worker。选中 gen17 的第二种候选，两个来源哈希均与 gen17 generation manifest 一致。

| 指标 | gen17 选择值 | 门槛 |
|---|---:|---:|
| self-play runner 生存率 | 50.0% | 45%–65% |
| runner 对 route-greedy 生存率 | 50.0% | 25%–50% |
| chaser 对 random 捕获率 | 100.0% | 正式 v3 45.8% 的基础上最多回退 2pp |
| chaser / runner blocked30 | 0% / 0% | 均为 0% |
| chaser / runner wall event | 0% / 0% | 均不超过 5% |
| chaser / runner ABAB | 4.2% / 0% | 均不超过 5% |
| chaser / runner recovery 依赖 | 4.2% / 0% | 均不超过 10% |
| chaser / runner 最大 recovery | 2 / 0 帧 | 均不超过 20 帧 |

## 唯一一次 final v2

| 模型与场景 | 捕获率 | runner 生存率 | 平均帧 |
|---|---:|---:|---:|
| 新模型 self-play | 56.2% | 43.8% | 516.7 |
| 新 chaser vs random | 100.0% | 0.0% | 168.0 |
| route-greedy vs 新 runner | 56.2% | 43.8% | 516.7 |
| 旧 final self-play | 4.2% | 95.8% | 866.4 |
| route-greedy vs 旧 final runner | 100.0% | 0.0% | 169.4 |
| 旧 best self-play | 37.5% | 62.5% | 641.7 |
| route-greedy vs 旧 best runner | 100.0% | 0.0% | 168.5 |

新模型 final 导航事件：

| 场景 | C wall | R wall | C ABAB | R ABAB | C recovery | R recovery | blocked30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| self-play | 0.0% | 2.1% | 2.1% | 4.2% | 2.1% | 6.2% | 两侧 0% |
| chaser vs random | 0.0% | 0.0% | 2.1% | 0.0% | 2.1% | 0.0% | 两侧 0% |
| route-greedy vs runner | 0.0% | 2.1% | 0.0% | 4.2% | 0.0% | 6.2% | 两侧 0% |

final 只运行了这一次，结果未用于调参，也不得覆盖或重复运行。

## 训练与事务证据

- 3 代 fresh smoke：`navigation-runner-selection-variant-smoke-20260801-v1`，seed `2026080143`；先训练 1 代，再不带 seed 恢复到 3 代。
- smoke 验证了 seed 继承、anchor 独立 checksum 文件、genome 变化、每代 final=champion、无 `.tmp` 和完成后的 no-op；no-op 前后树哈希均为 `56a4b81ddd09f28fdae58215af0eb649ce9767a47910dc808b8565d310919ac6`。
- 正式 run 的 40 代 chaser/runner champion 哈希各有 40 个唯一值；两个 anchor 哈希跨代稳定；所有代 final=champion；无临时文件残留。
- 正式 gen19 worker 曾以 `3221225477` access violation 退出一次；该代未提交并由 supervisor 重试成功。底层故障仍是“已隔离、未根治”，faulthandler 最后一行不能视为根因。

## 地图、UI 与测试

- corridor/rooms/sparse 各 1000 个 seed 的 3000 布局扫描已通过连通、出生合法、双格显式门洞和舒适路线门。
- 新增固定 seed `2026080201` 的 12 图 demo suite：三种结构各 4 张，覆盖 base、mirror、swapped、mirror-swapped；play 使用第一张，watch 循环全部 12 张。
- 完整门禁：`173 passed`；`pip check`、`compileall`、`git diff --check` 通过。
- 修复 demo suite 后，真实 watch 窗口显示 `/12`；日志记录 1–12 全部对局，画面从 11/12 经 12/12 回绕到 1/12，证明自动换图与完整循环正常。标题栏关窗后窗口消失，无 watch 窗口残留。
- `play chaser` 与 `play runner` 都已用冻结 gen17 在真实窗口加载，标题和人类/AI 角色对应正确，stderr 为空；两个窗口都经标题栏正常关闭且没有窗口残留。
- 后续真实窗口操作已观察到 F3 诊断层、R 重开、N 换图和 Esc 退出。20 局轮换 demo 诊断中追捕 19 局，暴露出 runner 在部分布局贴底横摆以及 chaser 隔墙同步横移的问题。用户于 2026-08-02 明确取消人工验收，因此该项不再是发布硬门，19/20 只作为缺陷诊断而非人工平衡结论。
- GUI 证据日志位于 `reports/training-logs/gui-watch-20260802.*.log`、`gui-play-chaser-20260802.*.log` 和 `gui-play-runner-20260802.*.log`。

## Git 与剩余风险

- 分支：`things2`
- 未提交、未推送；工作区包含本目标的源码、测试、计划和报告改动。
- `runs/` 为本地忽略产物；旧 checkpoints、旧 runs 与旧 final 未删除、移动或覆盖。
- 人工验收已由用户取消，不再阻塞目标；底部横摆与隔墙镜像追逐仍需在新 sensor 版本、fresh run 和全新评估 suite 中修复验证。
