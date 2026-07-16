# 追逃 NEAT AI

这是一个 pygame-ce 追逃环境：chaser 和 runner 使用两个独立的 NEAT 种群共同进化。训练以“可恢复、安全提交、真实行为评估”为准，不以 fitness 单独判定效果。

## 环境安装

Windows 推荐 Python 3.12.7 或更新的 3.12 补丁版本。此项目在 Python 3.12.1 上多次遇到解释器原生内存错误，因此训练和评估入口会拒绝 Windows 上低于 3.12.7 的 Python 3.12。

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

运行工程门禁：

```powershell
venv\Scripts\python.exe -m pytest -q
venv\Scripts\python.exe -m pip check
venv\Scripts\python.exe -m compileall -q main.py config src tests
```

## 安全训练

新训练必须显式使用 `--fresh`，并写入独立 `runs/<run-id>`：

```powershell
venv\Scripts\python.exe main.py --seed 20260716 --fresh --run-id formal-20260716 train-safe 60
```

恢复同一训练时不传 seed，程序会继承 manifest 中的原 seed：

```powershell
venv\Scripts\python.exe main.py --run-id formal-20260716 train-safe 100
```

如果已经完成 100 代，该命令只打印完成提示，不会重置或写文件。显式 seed、NEAT 配置哈希、状态版本、neat-python 版本或传感器版本不一致时会拒绝恢复。`--fresh` 也不会覆盖同名目录；需要使用新的 run id。

自定义状态路径会把模型、迷宫、manifest、选择结果和评估报告全部隔离在同一个父目录：

```powershell
venv\Scripts\python.exe main.py --seed 7 --fresh --state-path F:\training\experiment-a\state.pkl train-safe 3
venv\Scripts\python.exe main.py --state-path F:\training\experiment-a\state.pkl train-safe 20
```

训练目录使用 OS 排他锁；第二个写进程会立即失败。worker 崩溃或单代超过 300 秒时，supervisor 只重试尚未提交的当前代。Windows 原生错误弹窗会在 CLI/worker 中被抑制，错误仍保留退出码和 faulthandler 堆栈供诊断。

## Checkpoint 结构与恢复

```text
runs/<run-id>/
├── manifest.json                 # 唯一提交点，最后原子替换
├── training_state.pkl            # 原子状态镜像；恢复以 manifest 为准
├── .training.lock
├── generations/
│   ├── initial-<transaction>/
│   │   ├── state.pkl
│   │   ├── mazes.pkl
│   │   └── generation_manifest.json
│   └── 000000-<transaction>/
│       ├── chaser_gen0.pkl
│       ├── runner_gen0.pkl
│       ├── chaser_final.pkl
│       ├── runner_final.pkl
│       ├── mazes.pkl
│       ├── state.pkl
│       └── generation_manifest.json
├── metadata/selection.json
└── evaluations/final.json
```

每个文件先写临时文件、`fsync`，再原子替换。整代文件进入不可变目录后，状态镜像先更新，根 manifest 最后提交。崩溃可能留下未引用的取证目录，但恢复只加载 manifest 指向且 checksum 完整的最后一代；损坏或不兼容 pickle 不会静默加载。

首次全新训练前，旧 `checkpoints/` 会完整复制到 `runs/_legacy/<timestamp>/checkpoints/`，并生成逐文件 SHA-256 清单。源文件不会删除或覆盖。

## Checkpoint 选择与评估

选择集与训练集使用不同 seed 和地图指纹。选择器只比较同一代的 chaser/runner 组合，避免拼接互不兼容的两个角色：

```powershell
venv\Scripts\python.exe main.py --run-id formal-20260716 select-best 24
```

最终测试至少 48 张地图，包含 corridor、rooms、sparse 三种结构、随机出生点、镜像和交换出生点。选择完成后只运行一次：

```powershell
venv\Scripts\python.exe main.py --run-id formal-20260716 evaluate-final 48
```

`evaluations/final.json` 已存在时命令会拒绝覆盖。一次报告同时比较选中模型、旧 final、旧 best、stationary、random、route-greedy 和历史 champion，并记录：

- 捕获率与生存率；
- 平均帧数、最近路线距离、最终路线距离；
- chaser/runner 撞墙率、停滞率、访问格数和路线进展。

普通 `evaluate` / `evaluate-best` 使用选择数据，只用于开发诊断，不是最终测试。

## Play 与 Watch

先完成选择，再运行：

```powershell
venv\Scripts\python.exe main.py --run-id formal-20260716 play chaser
venv\Scripts\python.exe main.py --run-id formal-20260716 play runner
venv\Scripts\python.exe main.py --run-id formal-20260716 watch
```

Play 使用方向键或 WASD，Esc/关闭窗口退出。Watch 中 `R` 重开当前地图，`N` 切换下一张，Esc/关闭窗口退出；每局结束会自动切图。

## 训练行为设计

chaser 观察最短可行路线的下一 waypoint；runner 观察通往“距追兵最远的可达格”的逃生 waypoint。网络使用 7 输入、5 输出：前三项保留路线方向/距离，后四项是上、下、左、右是否合法；旧 champion 仍可按旧传感器语义重评，并忽略新增的未连接输入。控制器在 argmax 后继续使用本地合法动作掩码，并记录网络原本想撞墙的次数。训练同时使用：

- 当代 self-play 对手；
- 有界 Hall of Fame 历史 champion；
- stationary、route-greedy 等脚本基线；
- 访问格、逃生进展、撞墙和停滞的有界塑形。

路线查询按目标缓存 BFS 距离场，不再构造平方级全源路线表。
