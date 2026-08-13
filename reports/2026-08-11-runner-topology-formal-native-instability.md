# Runner topology 正式训练：原生不稳定性诊断与安全恢复边界

日期：2026-08-11

## 结论

`runner-hof-topology-formal-20260811-v1` 没有完成 40 代。可信提交点是
gen13，根 manifest 的 `next_generation=14`。gen14 连续 8 个 worker 均未提交，
supervisor 按上限停止。现有证据不支持把最后一个 Python 栈帧当作确定性代码根因；
跨路径的不可达类型状态、其他 Python 应用的 `0xc0000005`，以及 Windows WHEA
corrected machine check 共同把下一步指向系统/硬件稳定性分支。

不得通过重新调用 `train-safe` 来规避这 8 次失败。训练只有在系统诊断取得用户授权并
完成后，才能从根 manifest 指向的 gen13 做一次有界恢复。

## 正式 run 与提交完整性

- run：`runs/runner-hof-topology-formal-20260811-v1/`
- seed：`2026080256`
- behavior config SHA-256：
  `2ddcdffc0684c7ce6d705dc439c35154190ce5af5a5e65ff5cbd68034ad64a4b`
- 根 manifest：`generation=13`、`next_generation=14`
- 根 manifest SHA-256：
  `ED78836F9A007E58FF571E2987E579B71F21B411189160BB268469226E02E5D1`
- 根 state 与 gen13 提交 state 字节一致：
  `23c8c3534950012ee9afa686de8a6180831ee78d13934a30c73e559101580dd1`
- 根索引的 generation manifest 和 payload：`167/167` checksum 通过
- 两侧 final=champion：`14/14` 代全部通过
- gen14 artifact：无
- 可信训练文件：171 个，聚合 SHA-256：
  `b50655ddbcb8b4ed27bd8cd3271ac4cb785aa858c69370ea08f2122eb6597916`
- 未引用的 `.000001.6c22bc6b30f84843b7714631a91ccdf5.tmp` 是旧 gen1
  取证目录；未读取、删除或作为提交加载
- selection：未运行；`selection.json` 不存在
- final：未运行；`evaluations/final.json` 不存在

## gen14 失败序列

同一个已提交 gen13 state 的 8 次尝试依次为：

1. `3221225477`（`0xC0000005`）
2. Python exit 1
3. Python exit 1
4. `3221225477`（`0xC0000005`）
5. 300 秒 timeout
6. `3221225477`（`0xC0000005`）
7. `3221225477`（`0xC0000005`）
8. `3221225477`（`0xC0000005`）

栈和异常在 `navigation_guard`、`game_env`、`sensors`、`maze` 等无关热路径间漂移，
包含 `cell[0]` 的不可能 `KeyError`、float list index、`exec returned NULL` 等互不一致
状态。gen13 也曾在相同输入上先发生 exit 1、两次 access violation，随后成功提交。
这与稳定复现于同一函数/同一输入的确定性纯 Python 缺陷不符。

逐段命令、fitness 和退出序列保存在：
`reports/training-logs/runner-hof-topology-formal-20260811-v1-supervisor-summary.log`。

### 重启后的单次有界恢复

用户重启 Windows、未更新 BIOS 后，明确授权先试一次。恢复没有传 seed，目标总代数设为
15，并仅在该 supervisor 进程内把重试上限临时设为 1；源码、behavior hash 和
manifest 语义均未改变。

该唯一 worker 在 5.687 秒后以 exit 1 失败：

```text
SystemError: <built-in function exec> returned NULL without setting an exception
```

不可覆盖证据位于：
`runs/runner-hof-topology-formal-20260811-v1/metadata/training-attempts/gen000014/attempt-000001-698c5038ef1c/`。
记录中的 `containment_ready=true`、`process_status=failed`、
`commit_verified=false`；worker PID 为 36808。根 manifest 前后 SHA-256 均为
`ED78836F9A007E58FF571E2987E579B71F21B411189160BB268469226E02E5D1`。
没有 gen14 artifact，没有残留 Python 进程，也没有发起第二次尝试。该结果表明单纯重启
不足以消除故障，同时验证了新的 worker gate、取证和原子提交保护确实生效。

### WER 配置后的恢复与内存检查暂停点

用户随后配置了 `python.exe` 专用 WER LocalDumps：`DumpType=2`、`DumpCount=3`，
目录为 `reports/crash-dumps/`。配置核对通过后，只允许新增一次 gen14 attempt；由于前一条
post-reboot attempt 已占用序号 1，本次 supervisor 的持久总预算临时设为 2。

gen14 的 attempt 2 正常完成：

- worker PID：39116
- duration：228.813 秒
- fitness：chaser 1532.1、runner 1630.3
- `process_status=succeeded`、`commit_verified=true`
- 11/11 payload checksum 通过，state 镜像一致，两侧 final=champion

随后用标准入口、不传 seed，从 gen15 继续到目标 40。gen15 在唯一 attempt 中正常提交：

- worker PID：10712
- duration：235.719 秒
- fitness：chaser 1421.9、runner 1605.3
- 11/11 payload checksum 通过，state 镜像一致，两侧 final=champion

用户在 gen15 运行期间要求“这代训练完先暂停，以检查 Windows 内存”。gen15 提交后到
supervisor 被终止的极短窗口内，gen16 已自动开始。gen16 attempt 1 在 30.656 秒后以
Python exit 1 失败，异常仍是不可达状态：`_movement_delta()` 中的 `cell[0]` 触发
`KeyError: 0`。supervisor 随后创建了 attempt 2，但在该 attempt 提交前被终止；Job
清理了 worker，attempt 2 仅保留 start/spawn/launch 和双流日志，没有 final record。

当前暂停点：

- 根 manifest：`generation=15`、`next_generation=16`
- 根 manifest SHA-256：
  `C9B828EF9B896C5292526E6D909E49FE2B512C3F33BCC082FF9280AEB20082DD`
- gen16 提交：无
- Python 残留进程：无
- WER dump：无；gen16 本次是被 Python 包装后的 exit 1，不是未处理的原生崩溃
- selection/final：仍未运行

必须保留 gen16 的两个 attempt 目录作为取证；内存检查完成后，恢复仍只相信根 manifest
指向的 gen15，不得把 attempt 残留当作提交代。

## 仓库侧隔离与取证强化

失败后，`src/resilient_training.py` 的 supervisor 路径新增：

- 每个 attempt 独立且不可覆盖的 `attempt-start.json`、`attempt-spawn.json`、
  `attempt-launch.json`、stdout、stderr 和最终 `attempt.json`
- generation、跨 supervisor sequence、supervisor attempt、spawn/launcher/worker PID、
  十六进制退出码、timeout、持续时间、双流 checksum、manifest 前后 checksum
- Windows kill-on-close Job Object，timeout/异常时终止并 reap 进程树
- 正式 worker 启动 gate：spawn 后先纳入 Job、写 launch journal，最后才允许读取 state；
  supervisor 在 Job 分配前死亡或纳管失败时 worker 拒绝训练
- 无 gate 的 `--worker` 直接入口 fail-closed，不能绕过 TrainingLock 和 supervisor
- 非零退出、timeout、capture error 后统一核验根 manifest；已完成的原子提交不会重跑
- 按 generation 从持久 attempt 证据恢复 8 次预算，不能通过新 supervisor 清零
- 已存在 stdout/stderr 作为规范证据回读，避免异常路径丢失 worker PID

这些变化不改变 NEAT fitness、地图、传感器或对局行为，behavior config SHA 保持不变。
强化实现完成时的完整门禁结果：

- `280 passed`
- `pip check`：通过
- `compileall`：通过
- `git diff --check`：通过（仅已有行尾转换提示）

随后又补齐 3 个取证回归场景：capture error 发生在已提交代之后、timeout 预算跨
supervisor 继承，以及有 launch journal 但无 final record 的硬杀残留消耗预算。
`tests/test_resilient_training.py` 当前为 `62 passed`。补测后的整树门禁在
`tests/test_maze.py::test_all_kinds_scan_200_seeds_with_comfortable_random_starts`
执行 `src/maze.py:186` 时发生新的 `0xC0000005`，因此最新整树结果不能声称通过。
同一测试随后仅隔离复跑一次，结果为 `1 passed in 3.42s`，没有稳定断言失败；为避免
无 dump 的重复原生崩溃，没有继续重跑整套 pytest。

## 系统只读取证

### WHEA

Windows System 日志在 `2026-08-02 18:03:02 +08:00` 有 Event 19：

- Provider：`Microsoft-Windows-WHEA-Logger`
- Error Source：Corrected Machine Check
- Component：Processor Core
- Error Type：Internal parity error
- APIC ID：32
- MCA Bank：0
- `MciStat=0x8000004000050005`

这是处理器报告并由硬件或固件纠正的非致命机器检查。它是系统稳定性证据，但单条
事件不足以独立断言 CPU、内存、供电或主板中的哪一项损坏。

### 其他 Python 进程

Application/WER 日志显示另一款打包 Python 3.13 应用 `AALC.exe` 在
2026-07-29、2026-07-30 和 2026-08-07 多次于不同 `python313.dll` 偏移发生
`0xc0000005`。该应用与本仓库无关；它进一步削弱“只由本项目某行代码导致”的解释，
但不能排除该第三方应用自身也有独立缺陷。

### BIOS 与 dump

- 机器：ASUS ROG Strix G614JV
- 当前 BIOS：331，系统记录发布日期为 2024-11-11
- ASUS 官方支持页当前提供 BIOS 334（2026-06-22）
- WER `LocalDumps` 与 `LocalDumps\\python.exe` 均未配置
- F: 为 NTFS，可用空间约 393.3 GiB

官方来源：

- ASUS G614JV BIOS：<https://www.asus.com/supportonly/g614jv/helpdesk_bios/>
- Microsoft WHEA definitions：
  <https://learn.microsoft.com/windows-hardware/drivers/whea/windows-hardware-error-architecture-definitions>
- Microsoft WER LocalDumps：
  <https://learn.microsoft.com/windows/win32/wer/wer-settings>

## 需要用户授权的下一步

以下动作均未执行：

1. 将 BIOS 331 更新到 ASUS 官方 334，恢复默认电压并关闭任何降压/超频
2. 以管理员权限为 `python.exe` 配置 HKLM WER full dumps，最多保留 3 份，
   保存到 `reports/crash-dumps/`
3. 重启后运行内存/系统稳定性诊断
4. 诊断完成后只从可信 gen13 做一次有界 gen14 恢复

如果 gen14 再失败，必须保存新 attempt 和 dump 后停止分析，不得提高重试上限或新建
替代正式 run。只有 gen14 稳定提交后，才恢复到目标 40 代；随后才允许运行 selection
v28，冻结成功后才允许一次 final v28。

## 发布状态

- Git 分支：`things2`
- 未提交、未推送
- 工作区包含本目标的长期改动和本地报告
- `AGENTS.md` 的最终版本同步仍待整个目标完成后进行
