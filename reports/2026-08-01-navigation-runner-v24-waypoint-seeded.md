# v24 waypoint-prior 10 代训练与开发评估

## 结论

`waypoint-prior-v1` 成功把新种群的初始导航行为拉到接近确定性 waypoint
策略：gen0--4 在 suite22 上几乎没有墙事件，只有 2/24 局出现 runner ABAB
和恢复依赖。但进化一旦提高 runner 生存，就重新引入严重 ABAB 与恢复依赖；
因此 v24 未达到开发门，不进入 40 代、selection 或 final。

对 gen0 的逐帧诊断定位到剩余 2 局 ABAB 的共同原因：runner 到达短期目标后，
半径 8 的最外层前沿全部要求先返回刚离开的格子。把候选语义从“恰好最外层”修正为
“最多 8 格；优先不回头的最深内层前沿”后，同一 24 图重放的 self-play 与
route-greedy 两组均为 0 墙事件、0 ABAB、0 恢复依赖，但 runner 生存均为 0/24。
这满足原计划中“导航门通过但 runner 生存低于 25%”的唯一速度分支条件，所以下一轮
只尝试 runner 4.25，不尝试 4.5。

## 训练产物

- run id：`navigation-runner-waypoint-seeded-smoke-20260801-v1`
- seed：`2026080128`
- sensor：`dual-action-state-policy-v16`
- behavior hash：`70e68bcf9f6cc2e8788b7bf8c1a0517ffa5593208dc34de384f3b1a90eb83c31`
- 训练：gen0--9 完整提交，根 manifest 为 `generation=9`、
  `next_generation=10`
- worker：10 代均正常退出，没有原生崩溃或重试
- gen0--2 已在当时的 v16 源码下验证 target=3 no-op；27 个文件的树摘要为
  `8e2462d7f2c8594c8d14a8e6f86d08e2f73765ee98ec9887dc4a9d0cc7ef46e8`

## suite22 开发结果

开发 seed 为 `2026080126`，24 张地图。下表中的事件率单位为局数百分比；
random 为新 chaser 对 seeded-random runner 的捕获率。

| 代 | self 生存 | route 生存 | self R墙 | self R-ABAB | self R恢复 | route R-ABAB | route R恢复 | random 捕获 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0--4 | 4.2% | 4.2% | 0% | 8.3% | 8.3% | 8.3% | 8.3% | 100% |
| 5 | 50.0% | 50.0% | 4.2% | 87.5% | 91.7% | 87.5% | 91.7% | 100% |
| 6 | 25.0% | 37.5% | 16.7% | 100% | 100% | 100% | 100% | 95.8% |
| 7 | 0% | 0% | 4.2% | 45.8% | 62.5% | 37.5% | 58.3% | 100% |
| 8 | 4.2% | 4.2% | 25.0% | 8.3% | 66.7% | 8.3% | 66.7% | 100% |
| 9 | 4.2% | 4.2% | 50.0% | 45.8% | 79.2% | 45.8% | 79.2% | 91.7% |

正式 v3 gen31 在同一 suite22 上的对照为：self 生存 25.0%、route 生存 0%、
self runner ABAB 25.0%、self runner 恢复依赖 79.2%、route runner ABAB 0%、
route runner 恢复依赖 70.8%、random 捕获 50.0%（12/24）。

## 只读产物审计

在源码升版前后均未修改 run 内容。最终只读审计结果：

- 10 个 generation manifest 及其 60 个受管文件 checksum 全部匹配；
- 每代 `chaser_final == chaser_champion`、`runner_final == runner_champion`；
- 两侧各有 10 个不同 champion 哈希；
- 共 76 个文件（含 1 字节锁文件），无临时/预约文件；
- 不存在 `metadata/selection.json` 或 `evaluations/final.json`；
- 排除锁文件后的 75 文件树摘要：
  `9923c2e612e6e3aac6dcd884191a9b30c711642075e329966e9aebf91186dd8f`。

完整 10 代 no-op 未在 v17 源码下重跑，因为新 sensor 和速度会改变行为兼容哈希；
用新语义加载旧 run 应当拒绝，而不是为了补 no-op 证据伪造兼容。此前 gen0--2 的
同版本 no-op 证据仍有效。

## 诊断证据

- `reports/diagnostics/2026-08-01-navigation-v24-gen0-seed2026080126.json`
- `reports/diagnostics/2026-08-01-navigation-v24-gen0-avoid-first-step-probe-seed2026080126.json`

没有运行 suite22 selection，也没有查看或运行 final seed `2026071903`。
Windows 底层 access violation 仍仅被 worker/事务层隔离，未宣称根治。
