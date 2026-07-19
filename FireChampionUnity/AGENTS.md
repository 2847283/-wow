# Fire Champion AI 维护与修复手册

本文件是后续 AI 进入 `FireChampionUnity` 工程时的第一入口。目标是让 AI 在不破坏已有功能、用户改动和验证证据的前提下，快速定位模块、实施改进、复现故障、运行测试并生成可追溯交付物。

## 1. 开始工作前必须确认

1. 工程根目录：`F:\东西\智能体\项目\ai小玩意\FireChampionUnity`
2. 交付与测试输出：`F:\东西\智能体\项目\ai小玩意\outputs`
3. Unity：`F:\Unity\Editor\Unity.exe`
4. Unity 版本：`6000.4.10f1`
5. Windows Player：`..\outputs\FireChampionWindows\FireChampion.exe`
6. 启动场景：`Assets/Scenes/FireChampion.unity`
7. 当前正式构建、哈希和验收结果：`..\outputs\LATEST_BUILD.txt`
8. 当前差距和剩余风险：`docs/CurrentGapAudit-20260619.md`

进入工程后先执行：

```powershell
git status --short
Get-Content -LiteralPath ..\outputs\LATEST_BUILD.txt -Encoding UTF8
Get-Content -LiteralPath docs\CurrentGapAudit-20260619.md -Encoding UTF8 -TotalCount 110
```

工作区可能有大量用户或前序 AI 的未提交改动。不要执行 `git reset --hard`、`git checkout --`、批量清理或回滚不属于当前任务的文件。先阅读实际文件和差异，再在现状上继续。

## 2. 产品目标与不可破坏的核心约束

这是 Windows 优先的 Unity 2D 横版 1v1 羽毛球游戏，设计重点是操作手感、清晰反馈和短局重复可玩性。

核心模式：

- 快速比赛：玩家对 AI。
- 本地双人：两名玩家共用本机输入。
- 直接 IP / 局域网：主机权威模拟，客户端发送输入并接收快照。
- 火柴冠军赛：三轮锦标赛。
- 自由沙盒：喂球、落点目标、时机反馈和练习历史。
- 交互教程：移动、跳跃、发球、普通击球、扣杀和技能。

规则：

- 7 分制，领先 2 分获胜，11 分封顶。
- 锦标赛使用三局两胜。
- 得分方发球。
- 界外、触网和落地触发判分。

角色定位：

- `CORE`：均衡和稳定。
- `DASH`：速度与抢点。
- `HEAVY`：力量与高风险压制。
- `TRICK`：控球、变化和欺骗。

角色说明、属性、被动、小技能、满能量技能、AI、规则、球场、VFX、音频、布局和手感数值应优先来自：

`Assets/Resources/FireChampion/Data/fire_champion_balance.json`

不要把可调数值重新硬编码进 C#。若新增字段，同时更新 `FireChampionBalanceConfig.cs`、数据说明、默认兼容逻辑和项目验证器。

档案必须位于 Player 或工程旁的 `FireChampionRecords`：

`Path.Combine(Application.dataPath, "..", "FireChampionRecords")`

不要恢复到 `C:\Users\...\AppData\LocalLow`，不要把项目交付物写回 C 盘。正式交付物和 QA 报告优先写入 `..\outputs`。

付费能力只预留外观，不允许出售或解锁强度。

## 3. 当前可信基线

截至 `2026-07-19`，以下自动化证据已经通过：

- Unity 完整验证和 Windows x64 构建。
- 设置保存/读取、旧档案迁移、`.bak` 恢复、损坏主档修复和临时文件清理。
- 本地双人双方移动、跳跃、发球、击球、技能和真实 7 分结算。
- 教程完整步骤、练习目标/时间线/历史、三轮锦标赛及冠军清理。
- 可见 D3D11 30 秒性能门槛。
- 两个独立 Player 的真实 TCP 主客机终局同步和断线清理。
- 最终 Player 连续 3 小时、464 场、463 次确认重开。
- 四角色、三球场、有限物理状态、档案隔离和内存恢复。

权威证据在 `..\outputs\LATEST_BUILD.txt`。旧文档中若仍写某项“待完成”，以 `docs/CurrentGapAudit-20260619.md` 顶部的 `2026-07-19 Final Completion Result` 和最新输出清单为准。

不要把以下项目误报为已完成：

- 两名真人的操作手感、共用键盘舒适度和角色对局平衡。
- 两台物理电脑上的防火墙、NAT、公网路由、丢包和抖动。
- 睡眠/恢复、长时间真实断网和物理断电。
- 最终美术、动画、音频和 VFX 的主观品质验收。
- 按落点区域、左右方向和多拍序列进行更深层 AI 学习。

## 4. 代码与资源地图

### 启动与总流程

- `FireChampionRuntimeBootstrap.cs`：运行时入口和主对象创建。
- `FireChampionGame.cs`：比赛编排和生产流程连接点，仍是最大文件。
- `FireChampionGame.QaAdapter.cs`：仅存放 QA 启动、隔离和生产流程驱动适配。
- `FireChampionRuntimeTypes.cs`：运行时枚举、配置、状态、统计和网络快照类型。

不要继续把整套新功能堆进 `FireChampionGame.cs`。优先创建职责单一的状态、规则、渲染或服务模块，再在主流程中增加最小连接代码。生产玩法逻辑不得放进 `QaAdapter`。

### 比赛、输入与物理

- `FireChampionMatchRules.cs`：获胜、局数、发球犯规和扣杀制胜判定。
- `FireChampionMatchFlow.cs`：比赛结束和副作用流程。
- `FireChampionCourtCollision.cs`：球网、界外和场地碰撞。
- `FireChampionInputMapper.cs`：玩家输入映射。
- `FireChampionInputPulseBuffer.cs`：短按缓冲。
- `FireChampionCharacterMotion.cs`：角色运动。
- `FireChampionShotSelector.cs`：球路选择。
- `HitTimingFeedback.cs`：击球时机评估。

改规则、得分、发球、碰撞或击球时，必须增加验证器断言，并至少运行本地双人、模式流程或稳定性 QA 中与改动最接近的一项。

### AI

- `FireChampionAiController.cs`：实时 AI 输入决策。
- `FireChampionAiRoleTactics.cs`：角色打法。
- `FireChampionAiHabitCounter.cs`：根据玩家习惯选择克制策略。
- `FireChampionShotHabitMemory.cs`：高球、平抽、扣杀、短吊的长期和最近窗口记录。
- `FireChampionAiSimulation.cs`：确定性模拟和回归。

AI 增强必须保持“更会判断”，不能通过隐藏加速、超范围碰撞、无视动作时机或读取未来状态作弊。旧 H/F/S 档案迁移时不能凭空制造短吊历史。

### 联机

- `DirectIpSession.cs`：TCP 会话生命周期、收发和并发控制。
- `FireChampionBoundedLineReader.cs`：有界行读取，防止无限包。
- `FireChampionNetworkProtocol.cs`：包信封、编码、解码、字段和方向约束。
- `FireChampionNetworkMatchSync.cs`：主机/客户端比赛状态同步。
- `FireChampionNetworkHealth.cs`：连接健康和超时。
- `NetworkDiagnostics.cs`：Ping/Pong、RTT 和计数。
- `FireChampionNetworkLoopbackQa.cs`：进程内三轮连接/失败/重连验证。
- `FireChampionNetworkPlayerFlowQa.cs`：真实 Player 主机/客户端流程。
- `Tools/RunFireChampionTwoPlayerQa.ps1`：启动两个独立 Player 并生成汇总报告。

网络协议修改必须同时验证包长度上限、收包方向、畸形/未知/越界字段拒绝、Ping/Pong、静默超时、断开清理、重连、终局同步和协议兼容。

### 档案与设置

- `ProfileData.cs`：档案模型、路径和读写入口。
- `FireChampionAtomicFileStore.cs`：`.tmp`、`.bak` 和原子替换。
- `FireChampionProfileSemantics.cs`：JSON 语义校验。
- `FireChampionProfileRuntime.cs`：运行时档案状态。
- `FireChampionProfileSaveFeedback.cs`：保存结果反馈。
- `FireChampionSettingsSaveReloadQa.cs`：保存、迁移和恢复 Player QA。

保存失败时不能显示成功。档案结构变更要保留旧 JSON 兼容，并测试正常文件、旧文件、损坏主文件、有效备份、缺失备份和临时文件清理。QA 必须隔离并恢复正式档案的磁盘与内存状态。

### 模式状态

- `TutorialProgressTracker.cs`、`TutorialCoachData.cs`：教程步骤和提示。
- `PracticeDrillState.cs`、`PracticeSessionStats.cs`、`PracticeShotTimeline.cs`：练习状态与统计。
- `TournamentProgression.cs`：三轮锦标赛和续赛。
- `FireChampionModeFlowQa.cs`：真实教程、练习和锦标赛生产流程回归。
- `FireChampionLocalPvpFlowQa.cs`：本地双人真实操作与计分回归。

### 渲染、UI 与反馈

- `FireChampionLayout.cs`：集中布局计算。
- `FireChampionGuiTheme.cs`、`FireChampionGuiDrawing.cs`：主题和绘制基础。
- `FireChampionMainMenuRenderer.cs`：主菜单。
- `FireChampionMatchRenderer.cs`、`FireChampionWorldSceneRenderer.cs`：比赛世界。
- `FireChampionHudRenderer.cs`：比分、能量和比赛 HUD。
- `FireChampionOverlayRenderer.cs`：暂停、提示和叠层。
- `FireChampionSummaryRenderer.cs`：结算。
- `FireChampionNetworkMenuRenderer.cs`：联机菜单。
- `FireChampionPracticePanelRenderer.cs`：练习面板。
- `FireChampionTutorialPanelRenderer.cs`：教程面板。
- `FireChampionTournamentPanelRenderer.cs`：锦标赛面板。
- `FireChampionSettingsPanelRenderer.cs`：设置面板。
- `FireChampionVfxSystem.cs`、`FireChampionVfxAssets.cs`：VFX。
- `FireChampionAudioAssets.cs`、`ToneAudioPlayer.cs`：音频资源和兜底合成音。

UI 改动至少检查 `1280x720`，并关注 `960x540`、`1024x576` 等较小窗口。不得让文本、按钮、角色说明、结算卡和 HUD 重叠。视觉验收必须使用可见 Player 截图，不能用 `-nographics` 代替。

### 美术与资源

- `Assets/Resources/FireChampion/Characters/Masters`：角色主图。
- `Assets/Resources/FireChampion/Characters/Animations`：运行时 4x4 动画表。
- `ArtSources/FireChampion/Characters`：获批原始图。
- `Assets/Resources/FireChampion/Courts`：球场背景。
- `Assets/Resources/FireChampion/UI`：Logo、图标和徽章。
- `Assets/Resources/FireChampion/VFX`：透明 PNG 特效。
- `Assets/Resources/FireChampion/Audio`：WAV。
- `Assets/Resources/FireChampion/Fonts`：中文字体。
- `Assets/Resources/FireChampion/ASSET_SOURCES.md`：素材来源与授权记录。
- `FireChampionCharacterTextureImporter.cs`：角色纹理导入规则。
- `Tools/normalize_character_animation_sheet.py`：角色动画表规范化工具。

新增或替换素材时只使用授权清晰、可商用或自生成资源，并更新 `ASSET_SOURCES.md`。保留原始源图，运行时文件命名稳定，PNG 透明边缘、尺寸、切片和导入设置必须通过验证器。

### QA 与构建

- `FireChampionProjectValidator.cs`：项目级证明锚点，构建前自动执行。
- `BuildFireChampion.cs`：Windows x64、D3D11、1280x720 窗口构建。
- `FireChampionQaLaunch.cs`：QA 画面参数。
- `FireChampionQaCapture.cs`：Player 截图。
- `FireChampionQaPerformance.cs`、`FireChampionProfilerRecorderMetrics.cs`：可见性能报告。
- `FireChampionAutoMatchStabilityQa.cs`：单局/短时稳定性。
- `FireChampionContinuousMatchSoakQa.cs`、`FireChampionContinuousMatchSoakState.cs`：多局长期浸泡。
- `FireChampionQaReportWriter.cs`：安全报告写入。

修复缺陷时，先让验证器或专用 QA 能复现失败，再修代码，最后保留通过报告。不要只以“Unity 能编译”作为完成标准。

## 5. 标准 PowerShell 环境

在工作区根目录 `F:\东西\智能体\项目\ai小玩意` 使用：

```powershell
$Root = 'F:\东西\智能体\项目\ai小玩意'
$Project = Join-Path $Root 'FireChampionUnity'
$Outputs = Join-Path $Root 'outputs'
$Unity = 'F:\Unity\Editor\Unity.exe'
$Player = Join-Path $Outputs 'FireChampionWindows\FireChampion.exe'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
```

所有新日志和报告使用带时间戳的名称，避免覆盖历史证据。

## 6. 构建与验证操作

### 6.1 Unity 完整验证

```powershell
& $Unity -batchmode -quit `
  -projectPath $Project `
  -executeMethod FireChampionProjectValidator.ValidateOrThrow `
  -logFile (Join-Path $Outputs "unity-validator-$Stamp.log")
```

通过标志：

- 进程退出码为 `0`。
- 日志包含 `Fire Champion project validation passed.`
- 日志没有未处理异常、断言失败或 batchmode failure。

### 6.2 Windows 构建

```powershell
& $Unity -batchmode -quit `
  -projectPath $Project `
  -executeMethod BuildFireChampion.BuildWindowsExe `
  -logFile (Join-Path $Outputs "unity-build-$Stamp.log")
```

构建会先运行完整验证。通过标志：

- `Build Finished, Result: Success.`
- `Fire Champion Windows build result: Succeeded`
- `..\outputs\FireChampionWindows\FireChampion.exe` 存在。

若 Unity 许可证报错，先检查 Unity Hub 许可证状态和同一用户会话，不要修改项目来绕过许可证。

## 7. Player 回归操作

报告型 QA 可以使用 `-batchmode -nographics`；截图和正式性能测试必须使用可见 D3D11 Player。

### 7.1 设置、档案与恢复

```powershell
& $Player -batchmode -nographics `
  -logFile (Join-Path $Outputs "settings-$Stamp.log") `
  -firechampion-qa-settings-save-report (Join-Path $Outputs "settings-$Stamp.txt") `
  -firechampion-qa-exit-after-settings-save
```

要求报告 `passed=true`，并确认正式 `FireChampionRecords` 指纹未被 QA 改写。

### 7.2 本地双人生产流程

```powershell
& $Player -batchmode -nographics `
  -logFile (Join-Path $Outputs "local-pvp-$Stamp.log") `
  -firechampion-qa-local-pvp-report (Join-Path $Outputs "local-pvp-$Stamp.txt") `
  -firechampion-qa-exit-after-local-pvp
```

### 7.3 教程、练习与锦标赛

```powershell
& $Player -batchmode -nographics `
  -logFile (Join-Path $Outputs "mode-flow-$Stamp.log") `
  -firechampion-qa-mode-flow-report (Join-Path $Outputs "mode-flow-$Stamp.txt") `
  -firechampion-qa-mode-flow all `
  -firechampion-qa-exit-after-mode-flow
```

范围可改为 `tutorial`、`practice` 或 `tournament`。

### 7.4 60 秒稳定性

```powershell
& $Player -batchmode -nographics `
  -logFile (Join-Path $Outputs "stability-$Stamp.log") `
  -firechampion-qa-screen auto-match `
  -firechampion-qa-stability-report (Join-Path $Outputs "stability-$Stamp.txt") `
  -firechampion-qa-stability-duration 60 `
  -firechampion-qa-exit-after-stability
```

### 7.5 可见 D3D11 性能

```powershell
& $Player `
  -logFile (Join-Path $Outputs "performance-$Stamp.log") `
  -screen-fullscreen 0 -screen-width 1280 -screen-height 720 `
  -firechampion-qa-screen auto-match `
  -firechampion-qa-perf-report (Join-Path $Outputs "performance-$Stamp.txt") `
  -firechampion-qa-perf-warmup 2 `
  -firechampion-qa-perf-duration 30 `
  -firechampion-qa-exit-after-perf
```

测试期间保持窗口可见且获得焦点。要求 `sampleEligible=true`、`budgetPassed=true`、`passed=true`。不可用的 Unity 计数器必须标记为 unavailable，不能把无效零值当作通过证据。

### 7.6 两个独立 Player 的联机回归

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass `
  -File (Join-Path $Project 'Tools\RunFireChampionTwoPlayerQa.ps1') `
  -ExePath $Player `
  -OutputDirectory $Outputs `
  -RunId $Stamp
```

检查汇总、host、client 三份报告和两份日志。要求双方退出码为 0、流量交叉计数一致、比分/局数/终局状态一致、畸形包为 0、RTT 有样本、断开被检测、档案不变且没有残留进程。

### 7.7 连续浸泡

快速回归可先跑 10 分钟：

```powershell
& $Player -batchmode -nographics `
  -logFile (Join-Path $Outputs "soak-$Stamp.log") `
  -firechampion-qa-soak-report (Join-Path $Outputs "soak-$Stamp.txt") `
  -firechampion-qa-soak-duration 600 `
  -firechampion-qa-soak-min-matches 20 `
  -firechampion-qa-exit-after-soak
```

共享玩法、状态机、网络、档案或长期资源生命周期发生高风险修改时，再运行 3 小时门槛：

- `-firechampion-qa-soak-duration 10800`
- `-firechampion-qa-soak-min-matches 300`

长测必须绑定最终 Player 清单，并记录同一进程持续运行、内存、句柄、完成场数、重开次数、角色/球场覆盖、停滞、档案隔离和退出清理。

### 7.8 可见截图

```powershell
& $Player `
  -logFile (Join-Path $Outputs "capture-$Stamp.log") `
  -screen-fullscreen 0 -screen-width 1280 -screen-height 720 `
  -firechampion-qa-screen quick `
  -firechampion-qa-capture (Join-Path $Outputs "capture-$Stamp.png") `
  -firechampion-qa-capture-delay 2 `
  -firechampion-qa-exit-after-capture
```

常用 `-firechampion-qa-screen`：

- `settings`
- `network`
- `local-pvp`
- `practice`
- `tutorial`
- `tournament`
- `pause`
- `summary`
- `played-summary`
- `network-waiting`
- `network-connected`
- `vfx-preview`
- `quick`
- `auto-match`

可叠加角色、球场、动画、结算和教程状态参数，完整列表见 `README.md` 的“开发 QA 启动参数”。

## 8. 按修改范围选择最小验证集

| 修改范围 | 最低验证 |
| --- | --- |
| 文案、纯文档 | `git diff --check`，检查链接和编码 |
| JSON 数值、角色或规则 | Unity 完整验证 + 相关模拟/流程 QA |
| 输入、碰撞、得分、发球 | 完整验证 + 本地双人 + 60 秒稳定性 |
| 教程、练习、锦标赛 | 完整验证 + mode-flow 对应范围 |
| 档案、设置、迁移 | 完整验证 + settings 报告 + 正式档案指纹 |
| AI | 完整验证 + AI 模拟 + 60 秒稳定性，手感改动需真人复核 |
| 联机协议或会话 | 完整验证 + 三轮 loopback + 双 Player runner |
| UI、布局、美术、字体、VFX | 完整验证 + 可见截图 + 人工查看 |
| 性能或高频代码 | 可见性能报告 + 60 秒稳定性 |
| 跨模块或正式交付 | 完整验证 + build + 全套 Player 回归 + 合理时长浸泡 |

测试失败时不要降低门槛来制造通过。先保留失败日志，定位根因，修复后用新时间戳重跑。

## 9. 故障排查顺序

### 闪退、卡死或窗口消失

1. 先检查最新 `outputs` 日志、报告和 Windows 事件记录，不猜原因。
2. 用显式 `-logFile` 重现，把日志写到 F 盘。
3. 确认 `Unity`、`FireChampion`、`UnityCrashHandler64` 进程是否仍存在。
4. 区分启动/许可证、D3D 图形、脚本异常、无限循环、资源加载和原生崩溃。
5. Windows 构建应保持 D3D11、1280x720 窗口和 `useFlipModelSwapchain=false`，除非有新的对照证据支持修改。
6. 修复后运行同一路径的复现测试，并检查没有残留进程。

### 档案异常

1. 检查 Player 旁 `FireChampionRecords\fire_champion_profile.json`、`.bak` 和 `.tmp`。
2. 不直接删除用户档案。
3. 先记录文件指纹、读取保存状态和恢复原因。
4. 使用隔离目录复现，验证语义和原子恢复后再修改生产逻辑。
5. 确认保存失败不会显示成功，恢复后主文件会被修复。

### 联机异常

1. 记录主机/客户端地址、端口、角色、状态、RTT、包计数和断线原因。
2. 先跑进程内 loopback，再跑 `RunFireChampionTwoPlayerQa.ps1`。
3. 检查包方向、协议字段、过长行、静默超时、并发写、终局同步和清理。
4. 两台物理机问题额外检查 Windows 防火墙、路由/NAT 和端口占用；本机 loopback 通过不能证明真实网络通过。

### UI、字体或资源异常

1. 用 QA screen 打开精确页面并生成可见截图。
2. 检查 Player 日志中的 Resources 路径和 fallback。
3. 检查 PNG 尺寸、Alpha、导入设置、动画 4x4 网格和中文字体字形。
4. 在 1280x720 与较小窗口检查重叠、裁切和滚动。
5. 保留运行时 fallback，但不能用 fallback 掩盖正式资源缺失。

### 性能下降

1. 使用可见、有焦点的 D3D11 Player，不能用 Null/`-nographics` 结果作为画面性能结论。
2. 比较平均帧、P95、P99、最差帧、长帧、主线程计数和内存。
3. 检查 `OnGUI` 每帧分配、纹理重复加载、字符串拼接、无限事件列表和网络队列。
4. 优化后同时跑性能报告和 60 秒稳定性，避免只提高 FPS 却破坏玩法。

## 10. 实现纪律

- 先理解原始目标、当前行为、现有测试和用户最新要求，再修改。
- 使用现有模块和命名风格，不重复实现已有规则或状态。
- 新功能保持单一职责；只在真实复杂度下降时增加抽象。
- 关键边界加入确定性验证，尤其是得分、档案、协议和状态转换。
- 注释只解释不明显的约束、兼容性或原因。
- 数值调优优先放入 `fire_champion_balance.json`。
- 美术动画只负责表现，球拍接触点和碰撞仍由权威玩法状态决定。
- QA 代码不得改变普通双击启动行为，不得污染正式档案。
- 不修改无关文件，不重写用户未要求的历史，不删除旧交付包。
- 手感、平衡和主观表现不能仅凭自动化宣布完成。

## 11. 交付与收尾

正式交付时：

1. 从最新源码运行完整 validator。
2. 用同一源码构建 Windows Player。
3. 运行与改动范围匹配的 Player 回归。
4. 对最终 Player 生成文件清单和 SHA-256。
5. 需要长测时，测试该清单绑定的同一 Player，之后不得修改包内文件。
6. 在 `..\outputs` 创建新的时间戳 Windows ZIP 和 Unity 源工程 ZIP，保留旧包。
7. Windows ZIP 必须包含 `FireChampion.exe` 和 `FireChampion_Data/Managed/Assembly-CSharp.dll`。
8. 源工程 ZIP 必须包含 `Assets`、`Packages`、`ProjectSettings`、`Tools`、`docs`、`ArtSources`、`README.md` 和本文件。
9. 源工程 ZIP 排除 `Library`、`Builds`、`UserSettings`、`Temp`、`Logs`、`obj`、`.git`、`.vs` 和 `FireChampionRecords`。
10. 核验 ZIP 内部条目、非空文件数、排除路径、解压字节和 SHA-256。
11. 更新 `..\outputs\LATEST_BUILD.txt`，写明包名、哈希、测试证据、关键指标和剩余风险。
12. 运行 `git diff --check`，扫描最终日志，确认没有 Unity、Player 或 CrashHandler 残留进程。

不要覆盖或删除历史交付物。除非用户明确要求，否则不要提交、推送或清理工作区。

## 12. 后续 AI 的结果汇报格式

完成任务后用中文简明汇报：

- 问题根因或需求差距。
- 修改了哪些模块和资源。
- 修复了什么行为，是否有兼容性变化。
- 执行了哪些 validator、Player QA、截图、性能或浸泡测试。
- 关键报告路径与通过指标。
- 哪些项目仍需真人、双机或物理环境验收。
- 新交付物路径和 SHA-256（若创建）。

若测试未运行或失败，必须明确说明，不能把代码完成等同于验证完成。
