# 火柴冠军赛 Fire Champion

Unity 6000.4.10f1 2D 原型，实现了《火柴冠军赛》策划案的核心可玩闭环。

## 打开与运行

1. 用 Unity Hub 添加并打开本目录。
2. 打开 `Assets/Scenes/FireChampion.unity`。
3. 点击 Play。场景会通过运行时 Bootstrap 自动生成游戏。

## 打包 Windows EXE

在 Unity 顶部菜单选择：

`Fire Champion > Build Windows EXE`

输出路径：

`..\outputs\FireChampionWindows\FireChampion.exe`

Windows 构建会默认使用 Direct3D 11、1280x720 窗口模式启动，以避开部分 Unity 6000 + Direct3D 12 + 显卡驱动组合的启动闪退。

当前交付包：

- 玩家包：`..\outputs\FireChampion-Windows-YYYYMMDD-HHMM.zip`
- Unity 源工程包：`..\outputs\FireChampion-UnityProject-YYYYMMDD-HHMM.zip`

## 默认键位

P1:
- A / D：移动
- W：跳跃/上挑
- S + F：低/中球短吊，高球下压扣杀
- F：挥拍/发球
- G：技能

P2:
- 左 / 右：移动
- 上：跳跃/上挑
- 下 + K：低/中球短吊，高球下压扣杀
- K：挥拍/发球
- L：技能

键位可在游戏内“设置”页面重新绑定。

## 已实现内容

- 快速比赛 vs AI、本地双人、锦标赛、自由沙盒练习、交互教程、好友直连/局域网 IP。
- 7 分制、领先 2 分、11 分封顶、界外、触网、落地判分。
- 方向+时机击球，包含高远球、平抽/挑球、扣杀、玩家主动短吊和技巧型吊球，并带短挥拍命中窗口和输入缓冲。
- 3 段能量：1 段小技能，满 3 段可强化扣杀或释放角色强化技。
- 4 个角色：CORE、DASH、HEAVY、TRICK，主菜单会显示角色说明、打法建议、被动、小技能、满能量技能、能力差异和速度/扣杀/控球/容错能力条。
- 角色定位、优势、短板、适合玩家、核心能力数值，以及规则、AI、联机、球场物理、沙盒、能量、技能、挥拍、发球、主要球路手感、音效音量/兜底合成音提示、震屏/横幅反馈、VFX 时长/半径/事件上限和程序化 2D 视觉比例已放入 `Assets/Resources/FireChampion/Data/fire_champion_balance.json`，方便后续平衡性和表现调整。
- 四个角色现在使用各自的 1024x1024 透明 4x4 动画表，包含待机、步法、空中和挥拍四种状态；四张经用户确认的 512x512 角色母版保留在 `Assets/Resources/FireChampion/Characters/Masters`。`FireChampionCharacterAnimator.cs` 只负责表现状态和帧选择，`FireChampionMatchRenderer.cs` 以脚底锚点绘制并单独对齐球拍，不改变物理、碰撞或击球判定；旧 cutout 和程序化身体仍作为两级兜底。
- 内置官方 Noto Sans SC Regular 中文字体，许可文本随工程保存在 `Assets/Resources/FireChampion/Fonts`。`FireChampionFontAssets.cs` 在首屏前预热当前 UI 使用的中英数字字形，`FireChampionGuiTheme.cs` 将字体绑定到全部 IMGUI 样式，避免首次打开教程/设置时短暂缺字。
- 素材来源与后续导入规范记录在 `Assets/Resources/FireChampion/ASSET_SOURCES.md`；当前已有四套角色动画表及母版、旧角色 cutout、透明 PNG VFX、完整球场背景、生成 WAV 音效和 OFL 中文字体。角色生成提示词与验收约束记录在 `docs/CharacterMasterAssetPrompts-20260718.md`，未裁切原始生成图归档在工程根目录 `ArtSources`，不会进入玩家包。
- 3 个球场：道场、屋顶、未来场，支持可预读环境扰动和代码绘制的主题背景。
- 自由沙盒包含落点目标、命中率、连续命中、目标刷新、击球手感评分、甜区率、最近击球时间线和随档案保存的长期练习历史，用于基础手感练习。
- 交互教程包含进度提示、P1 键位实时高亮、场上目标标记、停滞提示和失败后的恢复建议；移动/跳跃、发球、击球、扣杀、技能五步推进状态已抽到 `Assets/Scripts/TutorialProgressTracker.cs`，并由 Unity 项目验证覆盖完整步骤流程。
- 锦标赛包含三轮具名 AI 对手、完整赛程面板、轮次提示、对手风格说明、逐轮难度、只记录荣誉/外观的奖牌奖励、随档案保存的锦标赛历史、中断后继续当前轮次的入口，以及重开活动锦标赛前的确认提示；三轮对手分别固定为 DASH、HEAVY、TRICK，而不是复用菜单里的 P2 角色。
- 外观预留已存在：P1/P2 可选择视觉配色，外观目录来自 `fire_champion_balance.json` 的 `cosmetics`，只改变颜色表现，不修改强度数值。
- AI 会保留玩家高远/平抽/扣杀/短吊的终身计数，但只用最近 36 次球路计算适应比例；至少有 9 个近期样本且占比超过 45% 才触发站位反制。短吊还必须是唯一主导类型才会令 AI 小幅前压；原有 H/F/S 的通用偏移与显著扣杀/平抽叠加规则保持不变。提示横幅只在真实反制生效时说明具体球路。玩家改变打法后，旧数据会随窗口滑出；旧版 H/F/S 计数型档案会按原比例迁移且不会凭空生成短吊记录。教程动作不会污染竞技习惯。四个角色还会读取 `ai.roleStyles`：CORE 均衡、DASH 偏快压和平抽、HEAVY 偏抓高球重扣、TRICK 偏短吊和调动。
- 本地档案保存昵称、键位、设置、战绩、徽章、AI 终身/近期习惯、练习历史与锦标赛续赛状态。Windows 构建会把这些记录写到 EXE 同目录下的 `FireChampionRecords`，不使用 C 盘 LocalLow 作为游戏档案目录；保存通过已刷盘的 `.tmp` 文件替换主档并维护 `.bak`，主 JSON 损坏时会自动读取备份并修复主文件。项目验证和 Player QA 会在隔离目录验证近期窗口往返、主动截断主档、验证恢复，再清理测试数据，不污染真实玩家档案。
- 主菜单会显示档案目录和最近一次档案读取/保存状态。
- 直连联机：主机监听端口，客机输入 IP 和端口加入；连接前会停在等待界面，主机向客机同步比分、局分、结算状态、赢家、比赛统计、角色、外观、球场、规则、球旋转和角色动画表现字段。客户端按右侧本地视角显示胜负并只记录一次战绩；主机重赛时客户端会从结算页自动回到比赛。新 50 字段快照保留对 42/34 字段旧包的读取兼容，43 至 49 字段的残缺扩展会被拒绝。
- 联机菜单和对局内会显示连接诊断，包括输入/快照收发计数、最近收发时间、RTT 延迟、Ping/Pong 计数、协议异常计数和静默超时提示。超过 `network.disconnectTimeoutSeconds` 未收到有效数据，或读写端明确关闭后，会进入“联机连接已中断”状态并提供返回联机菜单重连的入口。
- 直连联机运行时代码已拆到 `Assets/Scripts/DirectIpSession.cs`，每次 host/join 连接拥有独立 socket/线程/ping 状态，完整数据行通过会话写锁发送；超时策略和严格包解析分别位于 `FireChampionNetworkHealth.cs` 与 `FireChampionNetworkProtocol.cs`。输入、快照和 Ping/Pong 只有严格解析成功才会刷新连接活性，畸形/未知/过长数据不会污染比赛状态。
- 运行时枚举、规则配置、角色/球场/外观配置、玩家状态、输入包、比赛统计和网络快照已拆到 `Assets/Scripts/FireChampionRuntimeTypes.cs`。
- 键盘输入读取、教程按键高亮状态和键位重绑定赋值已拆到 `Assets/Scripts/FireChampionInputMapper.cs`；玩家按住下方向挥拍时会写入短吊意图，高球仍由 `FireChampionShotSelector.cs` 优先解析为扣杀，低/中球解析为短吊。联机客户端的瞬时按键由 `FireChampionInputPulseBuffer.cs` 保持，短吊意图不会在挥拍脉冲期间丢失。
- 教程步骤推进、卡住提示、失败恢复提示和完成文案已拆到 `Assets/Scripts/TutorialProgressTracker.cs`，主游戏脚本只负责喂入输入/击球/技能状态并显示结果。
- 胜局判断、几局几胜和发球犯规判定已拆到 `Assets/Scripts/FireChampionMatchRules.cs`。
- AI 输入决策、目标站位、落点预测、习惯适应提示和挥拍/技能选择已拆到 `Assets/Scripts/FireChampionAiController.cs`；近期四类球路窗口与旧档迁移由 `FireChampionShotHabitMemory.cs` 负责，唯一主导类型判定、方向性站位偏移和情境提示由 `FireChampionAiHabitCounter.cs` 负责，角色战术倍率和技能威胁窗口由 `FireChampionAiRoleTactics.cs` 解析。跳跃和挥拍随机只在进入机会窗口时抽取一次，不会因 144Hz 比 30Hz 多抽几次而变强；普通技能只在来球接近或需要明显补位时使用。
- AI 脚本化验证已拆到 `Assets/Scripts/FireChampionAiSimulation.cs`，覆盖四角色、三球场和典型球路，用于检查 AI 移动、挥拍、跳跃、技能、习惯适应和目标点边界；`tacticalDrop` 与 `dropHabitCounter` 是独立指标，分别证明 AI 会主动短吊和会反制玩家短吊习惯。
- 主菜单和比赛叠层布局计算已拆到 `Assets/Scripts/FireChampionLayout.cs`，窄窗口会隐藏右侧角色说明卡；主菜单标题/Logo 固定在首屏，左侧内容支持纵向滚动，避免 960x540、1024x576 和 1280x720 等窗口高度下按钮被裁掉或首屏像被卷走。比赛中的练习、教程、锦标赛、联机、暂停和结算面板也使用集中布局；这些布局已通过 Unity batchmode 验证并进入最新正式玩家包。
- 主菜单渲染已拆到 `Assets/Scripts/FireChampionMainMenuRenderer.cs`：Logo/header、角色/外观/球场选择、PVP 开关、模式入口、锦标赛续赛/重开确认、档案状态和右侧角色说明卡都通过 context/result 与主游戏脚本交互；真正的开始比赛、续赛、重开、切屏、保存和退出仍由主流程负责。
- 联机菜单渲染已拆到 `Assets/Scripts/FireChampionNetworkMenuRenderer.cs`：端口/IP 输入、目标分/能量/球速滑条、能力/场地开关、网络状态和诊断摘要都通过 context/result 与主游戏脚本交互；创建主机、加入主机、停止网络和切屏仍由主流程负责。
- IMGUI 基础绘制原语已拆到 `Assets/Scripts/FireChampionGuiDrawing.cs`，主游戏脚本只保留薄包装调用，方便后续继续抽离世界渲染和美术表现。按钮、输入框、滑条、滚动条、深色说明卡和高对比状态由 `FireChampionGuiTheme.cs` 统一生成，颜色与尺寸来自 `fire_champion_balance.json`；主菜单首屏优先显示比赛入口，联机菜单在窄窗口使用滚动布局。
- 音效资源加载已拆到 `Assets/Scripts/FireChampionAudioAssets.cs`，优先播放 `Assets/Resources/FireChampion/Audio` 下的 WAV；资源缺失时回退到 `ToneAudioPlayer` 的合成音。
- 比赛中的横幅、等待联机和暂停叠层渲染已拆到 `Assets/Scripts/FireChampionOverlayRenderer.cs`，通过 action enum 把按钮点击结果交回主游戏脚本处理，不直接修改比赛状态。
- 结算面板和胜负暗角背景已拆到 `Assets/Scripts/FireChampionSummaryRenderer.cs`：胜负标题、结算文案、最长回合/扣杀得分/失误/技能/发球犯规统计和“下一场/重开锦标赛/返回网络菜单/立即重赛/返回主菜单”按钮策略都通过 context/action 与主流程交互；锦标赛推进、重赛、联机停止和切屏仍由 `FireChampionGame.cs` 负责。
- 命令行 QA 适配层已拆到 `Assets/Scripts/FireChampionGame.QaAdapter.cs`：它只负责调用必须经过真实私有游戏流程的受控驱动、采样和报告回调；参数解析、状态机、判定和报告格式由各独立 QA 模块负责，正常比赛逻辑仍由主 partial 类及现有模块拥有。
- 档案运行时归一化已拆到 `Assets/Scripts/FireChampionProfileRuntime.cs`：默认键位补齐、昵称裁剪、角色/外观/球场索引钳制、锦标赛续赛轮次归一化和角色外观配色都由独立帮助类负责，`FireChampionGame.cs` 只保留调用点。
- 比赛世界渲染已开始拆到 `Assets/Scripts/FireChampionMatchRenderer.cs`：球场背景、场地线、球网、练习目标、教程标记、羽毛球、角色绘制和世界坐标换算都通过渲染 context 读取状态，不负责修改比赛流程；角色动态姿态由 `FireChampionCharacterMotion.cs` 独立计算，球拍命中位置仍由主玩法脚本计算并传入渲染器，避免影响击球判定。
- 比赛世界场景编排已拆到 `Assets/Scripts/FireChampionWorldSceneRenderer.cs`：背景、场地、球网、目标标记、双方角色、VFX、羽毛球和发球提示的绘制顺序由场景 renderer 统一处理；`FireChampionGame.cs` 只传入当前状态快照、球拍位置和发球方，不直接串联世界绘制步骤。
- 角色动画表由 `Assets/Scripts/FireChampionCharacterAnimationAssets.cs` 按角色代码加载；动画表缺失时回退到 `FireChampionCharacterAssets.cs` 的旧 cutout，再缺失时继续使用程序化角色。球场资源访问会钳制异常索引，并在启动时空载的纹理槽位被访问时按需重载、回退到首个可用背景，避免旧档案或瞬时加载失败产生黑底。
- 比赛 HUD 渲染已拆到 `Assets/Scripts/FireChampionHudRenderer.cs`：比分板、角色名、场地/局分说明、网络状态和能量条都通过 HUD context 读取状态，不直接改动比分、能量或网络流程；比分板、左右能量条和联机状态标签的屏幕锚点由 `FireChampionHudLayout` 集中计算。能量标题与段条使用独立矩形，窄屏会把能量面板移到比分板下方；validator 覆盖常见宽度下的面板、标题和段条不重叠/不越界行为。
- 击球、扣杀、得分和技能触发的 VFX 已拆到 `Assets/Scripts/FireChampionVfxSystem.cs`，透明 PNG 资源由 `Assets/Scripts/FireChampionVfxAssets.cs` 加载，旧程序化绘制继续作为 fallback；它只读取反馈表现参数，不改变碰撞、得分或能量逻辑。
- 自由沙盒练习面板已拆到 `Assets/Scripts/FireChampionPracticePanelRenderer.cs`：球速/能量/喂球控制、落点统计、击球手感、最近击球时间线和练习历史展示都通过 context/result 与主游戏脚本交互，主脚本只处理换目标、重置、重置球和返回主菜单等动作。
- 交互教程面板已拆到 `Assets/Scripts/FireChampionTutorialPanelRenderer.cs`：教程标题、步骤说明、进度、恢复提示、按键高亮和按钮动作都通过 context/action 与主游戏脚本交互，步骤完成条件仍由 `TutorialProgressTracker.cs` 负责。窄窗口下三个操作按钮使用独立底部操作栏，不会再被正文或恢复提示挤出面板。
- 锦标赛对局面板已拆到 `Assets/Scripts/FireChampionTournamentPanelRenderer.cs`：当前轮次、对手侦察、赛程奖励和历史统计都通过 context/result 与主游戏脚本交互，锦标赛推进、续赛和奖牌结算仍由原流程负责。
- 设置面板已拆到 `Assets/Scripts/FireChampionSettingsPanelRenderer.cs`：昵称、音量、震屏、高对比、键位列表、档案位置、状态和战绩摘要都通过 context/result 与主游戏脚本交互；保存、重置 AI 记忆、重置键位、清空练习历史、返回主菜单和实际按键捕获仍由主流程负责。
- 比赛结束后的胜负、战绩、锦标赛奖牌/续赛状态、徽章和结算文案生成已拆到 `Assets/Scripts/FireChampionMatchFlow.cs`。
- Unity 编辑器菜单 `Fire Champion > Validate Project` 可检查启动场景、平衡数据、UI/角色/球场/VFX/音效资源、基础赛制规则、档案进度与 JSON 保存/读取、教程五步流程、锦标赛续赛档案状态、AI 控制器基础行为、AI 脚本模拟、比赛结算流程、结算面板渲染分支和三轮本机联机异常恢复 loopback；Windows 构建前会自动运行该验证。

## 差距分析

当前差距与后续建议记录在：

`docs/GapAnalysis-20260618.md`

当前状态审计和下一步优先级记录在：

`docs/CurrentGapAudit-20260619.md`

## 开发 QA 启动参数

源码中提供了一个仅供开发/截图 QA 使用的启动参数，不会在普通双击启动时生效：

`-firechampion-qa-screen <screen>`

截图自动化还可以叠加：

`-firechampion-qa-capture <png-path> -firechampion-qa-capture-delay <seconds> -firechampion-qa-exit-after-capture`

Player 截图会等待启动参数生效后的下一次完整 IMGUI Repaint，再在帧末同步读取像素并写入 PNG；窗口化渲染用于视觉 QA，`-batchmode -nographics` 只用于不依赖画面的报告型 QA。

性能自动化还可以叠加：

`-firechampion-qa-perf-report <txt-path> -firechampion-qa-perf-warmup <seconds> -firechampion-qa-perf-duration <seconds> -firechampion-qa-exit-after-perf`

性能报告会在预热后记录平均帧时、P50/P95/P99、长帧/严重长帧、内存起止/增量、窗口焦点比例和图形设备。只有焦点比例、分辨率、图形上下文和帧时预算同时通过时才会输出 `sampleEligible=true` 与 `passed=true`；隐藏窗口报告只能作为后台循环烟测。

结算和球场截图 QA 还可以叠加：

`-firechampion-qa-summary <win|loss|tournament-final|network-client> -firechampion-qa-court <dojo|rooftop|future>`

`played-summary` 也可以叠加 `-firechampion-qa-summary <win|loss|tournament-final>`，用于从真实得分流程触发对应结算分支。

角色截图 QA 还可以叠加：

`-firechampion-qa-left-role <core|dash|heavy|trick> -firechampion-qa-right-role <core|dash|heavy|trick>`

角色动画状态截图 QA 还可以叠加：

`-firechampion-qa-animation-state <idle|footwork|airborne|swing>`

教程截图 QA 还可以叠加：

`-firechampion-qa-tutorial-step <1-5|move|serve|hit|smash|skill|complete>`

锦标赛截图 QA 还可以叠加：

`-firechampion-qa-tournament-state <match|resume-menu|restart-confirm>`

设置页截图 QA 还可以叠加：

`-firechampion-qa-settings-state <top|bottom|profile>`

设置保存/重载 QA 可以叠加：

`-firechampion-qa-settings-save-report <path> -firechampion-qa-exit-after-settings-save`

自动对局稳定性 QA 可以叠加：

`-firechampion-qa-stability-report <txt-path> -firechampion-qa-stability-duration <seconds> -firechampion-qa-exit-after-stability`

该报告会检查实际采样时长、帧数、计分/回合推进、自动对局状态、球与角色物理数值，以及连续无活动时间；失败时会在 `failure` 字段列出未通过条件。

连续多局浸泡 QA 可以独立运行：

`-firechampion-qa-soak-report <txt-path> -firechampion-qa-soak-duration <seconds> -firechampion-qa-soak-min-matches <count> -firechampion-qa-exit-after-soak`

该入口使用真实快速比赛、7 分制计分和结算流程，进入结算后自动开始下一场，并轮换四个角色和三个球场。测试只有在完整时长、最少场数、角色/球场覆盖和内存预热同时满足后才结束；报告会检查逐场重置、结算重启、角色/球场覆盖、物理有限值和边界、12 秒活动停滞、300 秒单场超时、预热后的分配内存增长，以及 F 盘正式档案主文件/`.bak`/`.tmp` 的 SHA-256 指纹与内存档案是否保持不变。单次时长支持 5 秒到 24 小时；报告路径失败也会被捕获并保证退出。不带退出参数时会恢复原档案和普通主菜单状态。它用于长期自动回归，不替代两名真人的手感/平衡验收或两台物理机的局域网/公网验收。

本地双人流程 QA 可以独立运行：

`-firechampion-qa-local-pvp-report <txt-path> -firechampion-qa-exit-after-local-pvp`

Production tutorial, practice, and tournament flow QA:

`-firechampion-qa-mode-flow-report <txt-path> -firechampion-qa-mode-flow <all|tutorial|practice|tournament> -firechampion-qa-exit-after-mode-flow`

The all-mode report drives real production progression, target/timing history, tournament transitions, return-to-menu behavior, finite state, and profile file/memory isolation.

Visible runtime performance QA:

`-firechampion-qa-screen auto-match -firechampion-qa-perf-report <txt-path> -firechampion-qa-perf-warmup 2 -firechampion-qa-perf-duration 30 -firechampion-qa-exit-after-perf`

The report combines focused D3D11 frame-time percentiles with official Unity `ProfilerRecorder` main-thread and memory counters. Counter validity and sample counts are explicit; unavailable release-Player counters are never reported as successful zero-value evidence.

Real two-Player direct-IP loopback QA:

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File Tools/RunFireChampionTwoPlayerQa.ps1 -ExePath <FireChampion.exe> -OutputDirectory <F-drive-output-directory>`

The runner launches independent hidden host/client Player processes, validates production input/snapshot/Ping/Pong traffic, synchronized terminal scoring and Summary state, malformed packet count, remote disconnect cleanup, profile isolation, log markers, process exits, and writes one aggregate report. It is a repeatable local transport acceptance test, not a substitute for two physical PCs, firewall/NAT, packet loss, or jitter testing.

该 Player 报告会在隔离的本地双人对局中依次验证 P1/P2 都是人工控制方、双方移动/跳跃/技能/发球、P1 平抽、P2 短吊、真实落地计分与 7 分结算，并用运行前后的文件指纹确认真实玩家档案没有被测试写入。它用于功能回归，不替代两名真人的手感和平衡验收。

可用值：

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
- `vfx` / `vfx-preview`
- `quick` / `quick-ai`
- `autoplay` / `auto-match` / `long-run`

这个入口用于自动截图、非主菜单界面布局检查和隔离式运行时报告，已用于验证设置顶部/底部档案位置、设置保存/重载、联机、本地双人、练习、教程首步/技能步/完成态、锦标赛比赛面板、锦标赛续赛菜单、锦标赛重开确认、暂停、结算预览、真实得分流程触发的结算、联机等待界面、联机已连接诊断面板、PNG VFX 预览、快速比赛自动发球烟测和自动对局长运行烟测。QA 启动会阻止测试过程写入正式本地档案；当前最新正式玩家包以 `..\outputs\LATEST_BUILD.txt` 中列出的已验证包为准。

## 联机说明

首版为直接 IP 模式：
- 同一局域网下，客机输入主机局域网 IP。
- 默认端口为 `27777`。
- 主机可在 Windows 终端运行 `ipconfig`，查看当前网络适配器的 IPv4 地址。
- 若跨公网，需要自行处理端口转发或防火墙放行。

当前网络模型是主机模拟并向客机同步快照，优先响应与原型可玩性。Unity 验证会使用同一对会话对象连续跑三轮 127.0.0.1 loopback：第一轮注入畸形输入、快照、Ping 和未知包后验证正常突发流量并检测对端关闭；第二轮抑制 Pong 验证静默超时；第三轮在两类失败后重新连接并再次交换至少 8 组输入、8 组快照和 Ping/Pong。它仍不等于两台电脑真实 LAN/公网环境已验收；防火墙提示、路由器/NAT、丢包抖动和跨公网端口转发仍需真机验证，后续也可替换为中继或权威服务器。
