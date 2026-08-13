# 2026-07-22 导航与 Runner v8 暂停报告

## 状态

本轮已完成源码实现、测试、地图扫描、多组 fresh smoke、三次正式 40 代训练和三套独立 selection；没有任何新 run 通过全部 selection 硬门。因此：

- 当前可用的冻结模型仍是 `formal-20260716-v3` 第 31 代；
- 所有 v7/v8 run 都是本地开发证据，不得称为已发布模型；
- `final` seed `2026071903` 仍未运行、未查看；
- 目标在训练产物与诊断已保存后暂停，等待下次显式继续；
- `AGENTS.md` 暂不更新，因为总目标尚未达到验收并结束。

## 当前源码语义

- `STATE_VERSION=9`；
- `sensor_version=bipolar-legality-v8`，输入仍为 11 维；
- v8 对当前网络把四个合法方向编码为 `-1/+1`，旧 v3-v7 仍按原版本生成 `0/1` legality 与 7/11 维观察；
- runner 使用 v7 的状态化短期目标、3 格切换裕量和到达目标格中心后重规划；
- NavigationGuard 按角色实际 sensor goal 计算路线进展；
- chaser 停滞惩罚为 `0.5/帧`；
- Hall of Fame 每个 genome 覆盖 2 张训练地图；
- 每局墙 streak、ABAB、恢复触发均为 0 时奖励 100 分；原恢复罚 `20/次、封顶100` 和往返罚 `0.25/帧、封顶50` 保持不变；
- 当前 `behavior_config_sha256` 为 `79abc4b119dfe6ce3d104f0cadff3d029bcd09c46dc1846dd1752b6107c28540`；
- 当前 selection suite 为 v6，seed `2026072204`，已经消费，后续不得复用调参。

## 本轮正式训练与选择

| run | sensor / 训练语义 | selection | 结果 |
|---|---|---|---|
| `navigation-runner-stable-20260722-v1` | v7 状态化 runner 目标 | suite v4 / `2026072202` | 40 代无通过；导航全门 0 代 |
| `navigation-runner-bipolar-20260722-v1` | v8 bipolar legality + chaser 停滞罚 | suite v5 / `2026072203` | 40 代无通过；gen16、gen36 导航全门通过，但 route 生存 66.7%/87.5%、self-play 生存 12.5%/8.3% |
| `navigation-runner-clean-hof-20260722-v1` | v8 + HOF 2 图 + 干净导航奖励 | suite v6 / `2026072204` | 40 代无通过；route 生存门 0/40、恢复依赖门 0/40、导航全门 0/40 |

最后一个正式 run 的事务状态：

```text
run: navigation-runner-clean-hof-20260722-v1
generation: 39
next_generation: 40
committed generations: 40 (0..39)
files checked by no-op audit: 285
changed after no-op: 0
temporary files: 0
```

40 个 generation manifest 与全部 pickle checksum 均可加载；每代 `chaser_final`/`runner_final` 哈希均等于同代已评估 champion；根 state 与 manifest 均指向 `next_generation=40`。

## suite v6 诊断

正式 v3 在同一 suite 上的 chaser-vs-random 捕获率为 58.3%。新 run 的 40 个同代联合候选硬门通过数量：

| 门 | 通过代数 |
|---|---:|
| runner 对 route-greedy 生存 25%-50% | 0/40 |
| self-play runner 生存 45%-65% | 3/40 |
| 两侧连续实际受阻 30 帧为 0 | 40/40 |
| 墙事件率不超过 5% | 15/40 |
| ABAB 事件率不超过 5% | 15/40 |
| 恢复依赖率不超过 10% | 0/40 |
| 每次恢复不超过 20 帧 | 40/40 |
| chaser-vs-random 回归不超过 2 个百分点 | 33/40 |

最低恢复依赖附近的候选仍明显失败：gen26 的 chaser/runner 恢复依赖为 16.7%/33.3%，route 生存 0%，self-play 生存 4.2%。gen30、gen38 的 chaser 恢复为 0，但 runner 恢复仍为 37.5%，两种生存均为 0。

速度 4.25 分支没有启动。规则要求“导航门已通过但 runner 对 route-greedy 生存低于 25%”；suite v6 没有导航全门通过代，suite v5 的两个导航通过代反而高于 50%。本轮也没有尝试 4.5。

## 测试与安全证据

- 完整 pytest：`114 passed`；
- `pip check`：通过；
- `compileall`：通过；
- `git diff --check`：通过，仅显示既有 LF/CRLF 提示；
- 地图正式前扫描：corridor/rooms/sparse 各 1000 个 seed，共 3000 个布局全部通过；
- 多个 fresh smoke 验证了 gen0 人为中断、无 seed 恢复、checksum、genome 变化、final=champion 与完成后 no-op；
- 旧 final SHA-256 保持 `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`；
- selection 均只写 `selection-diagnostics.json`，没有手工创建 `selection.json`；
- final v2 没有运行。

训练期间 v7 正式 run 的 gen26 worker 曾以 `3221225477` 退出并被 supervisor 对未提交代重试成功。后续 v8 正式 run 未观察到重试。底层 access violation 仍只是被事务 worker 隔离，未定位、未根治。

## 未完成项

- 真实 GUI 的 12 张演示地图、按键/R/N/自动换图/Esc/关窗验证未完成；
- 20 局人追 AI runner 的人工捕获统计未完成；
- 没有合格 selection，因此 final、发布指标对比和冻结新模型均未执行；
- 没有 commit 或 push；工作树仍保留本目标的未提交源码、测试、报告和工具改动。

## 下次继续边界

1. 不得复用 selection seeds `2026072202`、`2026072203`、`2026072204`；建立 suite v7 与全新 selection seed。
2. 从 runner 恢复依赖的具体原因和训练 episode 分布继续诊断，重点比较 gen26、gen30、gen38，而不是继续加大通用奖励。
3. 保持 `CHASER_SPEED=5.0`、`RUNNER_SPEED=4.0`，除非新的同代候选先通过全部导航门且 route 生存低于 25%。
4. 只有 selection 冻结成功后，才能对未见的 `2026071903` 运行一次 48 图 final。
5. 总验收完成后再更新 `AGENTS.md`，并如实记录 GUI、人工验证与 access violation 的剩余风险。
