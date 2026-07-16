# 2026-07-16 训练安全性与真实行为评估

## 固定产物

- 训练 run：`runs/formal-20260716-v3`
- seed：`20260716`
- 完整代：40（generation 0–39）
- 联合选择集：24 张地图，选择同代 generation 31
- 最终测试集：48 张唯一地图，seed `2026071603`
- selection SHA-256：`f6e9f7b39eb674ba913a63f4e459455b1cf73199697ffd345d1d23b9706c11a5`
- final report SHA-256：`f45ac8bf722364213f5cc3469f5c876ac5cb6bcabd343ede374580353d1976fd`

`runs/` 是本地训练产物且被 Git 忽略；本报告固定关键证据和哈希。完整报告位于
`runs/formal-20260716-v3/evaluations/final.json`。

## 48 图独立最终测试

下表使用同一遍最终测试结果，未用最终测试集反向选择 checkpoint。

| 模型/场景 | 捕获率 | 生存率 | 平均帧 | 最近距离 | 最终距离 | Chaser 撞墙 | Runner 撞墙 | Chaser 格数 | Runner 格数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| selected / self-play | 47.9% | 52.1% | 543.1 | 299.0 | 337.3 | 11.7% | 0.9% | 26.0 | 17.7 |
| legacy best / self-play | 12.5% | 87.5% | 800.1 | 507.7 | 559.8 | 8.2% | 92.4% | 15.6 | 6.4 |
| legacy final / self-play | 8.3% | 91.7% | 833.2 | 606.9 | 680.1 | 87.8% | 94.3% | 11.5 | 9.4 |
| selected chaser / stationary | 41.7% | 58.3% | 585.0 | 382.1 | 384.2 | 12.1% | 0.0% | 22.6 | 1.0 |
| legacy best chaser / stationary | 41.7% | 58.3% | 585.0 | 433.8 | 434.2 | 6.2% | 0.0% | 20.1 | 1.0 |
| selected chaser / random | 39.6% | 60.4% | 607.5 | 339.4 | 381.5 | 13.2% | 0.0% | 24.1 | 15.4 |
| legacy best chaser / random | 43.8% | 56.2% | 586.6 | 384.9 | 426.2 | 7.9% | 0.0% | 20.5 | 15.7 |
| route-greedy / selected runner | 100.0% | 0.0% | 165.2 | 14.0 | 16.9 | 0.0% | 0.0% | 41.5 | 17.5 |
| route-greedy / legacy best runner | 100.0% | 0.0% | 168.9 | 15.0 | 20.2 | 0.0% | 78.3% | 43.1 | 6.8 |

结论：self-play 捕获率显著提高；runner 撞墙率下降两个数量级，访问格数约为旧 best 的
2.8 倍。对 stationary 捕获率持平；对 random 捕获率比旧 best 低 4.2 个百分点，作为已知
回退保留，不以训练 fitness 掩盖。

## 安全与工程验证

- 根目录 `pytest`：75 passed。
- `pip check`：No broken requirements found。
- `compileall`：通过。
- gen0/gen1 的 chaser 与 runner SHA-256 均不同。
- generation 39 的 `*_final.pkl` SHA-256 分别等于同代 champion。
- 完成后的 no-op 恢复不改变 manifest/state 哈希。
- legacy final/best/mazes/state 六个文件哈希与修改前基线完全一致。
- 多次真实 worker access violation、普通异常和人为中断均从最后完整代恢复；未发现临时文件残留。
- GUI 冒烟：play/watch 窗口可见；watch 自动从地图 1 切换到地图 2；关闭窗口后进程退出码为 0。

## 剩余风险

本机在 Anaconda Python 3.12.7 和官方 Python 3.14.0 中都复现了随机对象/迭代器损坏，
说明原生 access violation 不能由仓库代码完全根治。项目已通过弹窗抑制、一次性 worker、
300 秒超时、同代重试、排他锁和事务 checkpoint 把影响限制为可恢复的当前代失败。若系统层
问题加重到连续 8 次失败，训练会明确停止而不会覆盖最后完整代。
