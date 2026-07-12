using System.Globalization;
using UnityEngine;

public sealed class FireChampionGame : MonoBehaviour
{
    private float CourtHalfWidth = 8.0f;
    private float GroundY = 0.0f;
    private float NetHeight = 1.25f;
    private float Gravity = -9.4f;
    private float ShuttleDrag = 0.72f;

    private FireChampionBalanceConfig balance;
    private BalanceGameplay gameplay;
    private CharacterConfig[] roster;
    private CourtConfig[] courts;
    private CosmeticConfig[] cosmetics;

    private ProfileData profile;
    private RulesetConfig rules;
    private RulesetConfig networkRules;
    private PlayerActor leftPlayer;
    private PlayerActor rightPlayer;
    private ShuttleState shuttle;
    private MatchStats stats;
    private DirectIpSession network;
    private AudioSource audioSource;
    private ToneAudioPlayer tonePlayer;
    private FireChampionAudioAssets audioAssets;
    private Texture2D pixel;
    private Texture2D discTexture;
    private FireChampionUiAssets uiAssets;
    private FireChampionCourtAssets courtAssets;
    private FireChampionCharacterAssets characterAssets;
    private readonly PracticeDrillState practiceDrill = new PracticeDrillState();
    private readonly HitTimingFeedback hitTimingFeedback = new HitTimingFeedback();
    private readonly PracticeSessionStats practiceSessionStats = new PracticeSessionStats();
    private readonly PracticeShotTimeline practiceShotTimeline = new PracticeShotTimeline();
    private readonly FireChampionVfxSystem vfxSystem = new FireChampionVfxSystem();

    private ScreenState screen = ScreenState.MainMenu;
    private ScreenState lastObservedScreen = (ScreenState)(-1);
    private GameMode mode = GameMode.QuickAi;
    private GameInput leftInput;
    private GameInput rightInput;
    private int leftScore;
    private int rightScore;
    private int leftGames;
    private int rightGames;
    private int tournamentRound;
    private float scale;
    private float courtBottom;
    private float bannerTimer;
    private float networkSendTimer;
    private string banner = "";
    private string summaryTitle = "";
    private string summaryDetails = "";
    private string joinIp = "127.0.0.1";
    private string portText = "";
    private string rebindTarget = "";
    private bool waitingForServe;
    private Side server = Side.Left;
    private Side lastHitter = Side.Left;
    private bool matchOver;
    private bool lastMatchPlayerWon;
    private bool paused;
    private bool showCourtRulesInPvp;
    private bool showAbilitiesInPvp;
    private bool practiceFeeder = true;
    private bool confirmTournamentRestart;
    private bool qaFreezeMatch;
    private bool qaAutoPlay;
    private bool qaSuppressProfileSave;
    private bool qaShowTutorialCoachWhileFrozen;
    private float sandboxBallSpeed = 1.0f;
    private float sandboxEnergy = 1.0f;
    private float courtPhase;
    private float screenShakeTimer;
    private float screenShakeMagnitude;
    private Vector2 screenShakeOffset;
    private Vector2 mainMenuScroll;
    private Vector2 infoScroll;
    private Vector2 settingsScroll;
    private Vector2 practiceToolsScroll;
    private Vector2 tournamentPanelScroll;
    private readonly TutorialProgressTracker tutorialProgress = new TutorialProgressTracker();
    private readonly FireChampionNetworkMatchSync networkMatchSync = new FireChampionNetworkMatchSync();
    private float networkJumpPulseTimer;
    private float networkSwingPulseTimer;
    private float networkSkillPulseTimer;

    private void Awake()
    {
        QualitySettings.vSyncCount = 0;
        Application.targetFrameRate = 60;
        Application.runInBackground = true;
        DontDestroyOnLoad(gameObject);
        pixel = new Texture2D(1, 1, TextureFormat.RGBA32, false);
        pixel.SetPixel(0, 0, Color.white);
        pixel.Apply();
        discTexture = FireChampionGuiDrawing.CreateDiscTexture(96);
        uiAssets = FireChampionUiAssets.Load();
        courtAssets = FireChampionCourtAssets.Load();
        characterAssets = FireChampionCharacterAssets.Load();
        balance = FireChampionBalanceConfig.Load();
        gameplay = balance.gameplay;
        ApplyGameplayTuning();
        roster = balance.CreateCharacterRoster();
        courts = balance.CreateCourtConfigs();
        cosmetics = balance.CreateCosmetics();
        networkRules = balance.StandardRules();
        portText = balance.network.defaultPort.ToString(CultureInfo.InvariantCulture);
        audioSource = gameObject.AddComponent<AudioSource>();
        audioSource.playOnAwake = false;
        tonePlayer = new ToneAudioPlayer();
        audioAssets = FireChampionAudioAssets.Load();
        profile = ProfileStore.Load();
        NormalizeProfile();
        ApplyQaCourtOverride(FireChampionQaLaunch.CourtIndexFromCommandLine());
        ApplyQaRoleOverride(FireChampionQaLaunch.LeftRoleIndexFromCommandLine(), FireChampionQaLaunch.RightRoleIndexFromCommandLine());
        rules = balance.StandardRules();
        network = new DirectIpSession(balance.network.pingIntervalSeconds, balance.network.pingRetrySeconds);
        StartMatch(GameMode.QuickAi);
        screen = ScreenState.MainMenu;
        ApplyQaLaunch(FireChampionQaLaunch.FromCommandLine());
        ApplyQaCapture(FireChampionQaCapture.FromCommandLine());
        ApplyQaPerformance(FireChampionQaPerformance.FromCommandLine());
        ApplyQaSettingsSaveReload(FireChampionSettingsSaveReloadQa.FromCommandLine());
        ApplyQaAutoMatchStability(FireChampionAutoMatchStabilityQa.FromCommandLine());
    }

    private void ApplyGameplayTuning()
    {
        CourtHalfWidth = gameplay.court.courtHalfWidth;
        GroundY = gameplay.court.groundY;
        NetHeight = gameplay.court.netHeight;
        Gravity = gameplay.court.gravity;
        ShuttleDrag = gameplay.court.shuttleDrag;
        sandboxBallSpeed = gameplay.practice.defaultBallSpeed;
        sandboxEnergy = gameplay.practice.defaultEnergyMultiplier;
    }

    private void ApplyQaRoleOverride(int leftRoleIndex, int rightRoleIndex)
    {
        if (profile == null || roster == null || roster.Length == 0)
        {
            return;
        }

        bool applied = false;
        if (leftRoleIndex >= 0)
        {
            profile.selectedLeftCharacter = Mathf.Clamp(leftRoleIndex, 0, roster.Length - 1);
            applied = true;
        }

        if (rightRoleIndex >= 0)
        {
            profile.selectedRightCharacter = Mathf.Clamp(rightRoleIndex, 0, roster.Length - 1);
            applied = true;
        }

        if (applied)
        {
            qaSuppressProfileSave = true;
        }
    }

    private void OnDestroy()
    {
        if (network != null)
        {
            network.Stop();
        }

        if (qaSuppressProfileSave)
        {
            return;
        }

        CommitPracticeSessionToProfile(false);
        ProfileStore.Save(profile);
    }

    private void Update()
    {
        float dt = Mathf.Min(Time.deltaTime, gameplay.court.maxFrameDelta);
        courtPhase += dt;
        UpdateScreenShake(dt);
        if (!qaFreezeMatch)
        {
            vfxSystem.Update(dt);
        }
        if (!string.IsNullOrEmpty(rebindTarget))
        {
            CaptureRebindKey();
            return;
        }

        if (screen != ScreenState.Playing)
        {
            if (screen == ScreenState.Summary && mode == GameMode.NetworkClient)
            {
                network.Tick();
                if (network.IsConnected)
                {
                    ReceiveNetworkSnapshot();
                }
            }

            return;
        }

        if (Input.GetKeyDown(KeyCode.Escape))
        {
            paused = !paused;
        }

        if (mode == GameMode.NetworkHost || mode == GameMode.NetworkClient)
        {
            network.Tick();
        }

        if (qaFreezeMatch || paused || matchOver)
        {
            return;
        }

        if ((mode == GameMode.NetworkHost || mode == GameMode.NetworkClient) && !network.IsConnected)
        {
            return;
        }

        if (mode == GameMode.NetworkClient)
        {
            UpdateNetworkClient(dt);
            return;
        }

        ReadInputs();
        if (qaAutoPlay)
        {
            leftInput = BuildAiInput(leftPlayer, rightPlayer, dt);
        }

        if (mode == GameMode.NetworkHost)
        {
            rightInput = network.RemoteInput;
        }
        else if (rightPlayer.isAi)
        {
            rightInput = BuildAiInput(rightPlayer, leftPlayer, dt);
        }

        UpdatePlayer(leftPlayer, leftInput, dt);
        UpdatePlayer(rightPlayer, rightInput, dt);
        UpdateSkill(leftPlayer, leftInput, dt);
        UpdateSkill(rightPlayer, rightInput, dt);
        UpdateServeOrRally(dt);
        UpdateEnergy(dt);
        UpdateTutorialCoachTimer(dt);
        UpdateTutorialProgress();

        if (mode == GameMode.NetworkHost)
        {
            networkSendTimer -= dt;
            if (networkSendTimer <= 0.0f)
            {
                networkSendTimer = gameplay.court.networkSendInterval;
                network.SendSnapshot(CaptureSnapshot());
            }
        }
    }

    private void OnGUI()
    {
        if (!string.IsNullOrEmpty(rebindTarget))
        {
            CaptureRebindKey();
        }

        GUI.skin.label.fontSize = 18;
        GUI.skin.label.richText = true;
        GUI.skin.label.wordWrap = true;
        GUI.skin.button.fontSize = 17;
        GUI.skin.box.fontSize = 17;
        GUI.skin.box.richText = true;
        GUI.skin.textField.fontSize = 16;
        HandleScreenEntry();

        bool matchView = screen == ScreenState.Playing || screen == ScreenState.Summary;
        if (matchView)
        {
            DrawGameWorld();
            if (screen == ScreenState.Summary)
            {
                FireChampionSummaryRenderer.DrawBackdrop(pixel, lastMatchPlayerWon);
            }
            else
            {
                DrawHud();
            }
        }
        else
        {
            DrawMenuBackdrop();
        }

        switch (screen)
        {
            case ScreenState.MainMenu:
                DrawMainMenu();
                break;
            case ScreenState.Settings:
                DrawSettings();
                break;
            case ScreenState.Network:
                DrawNetworkMenu();
                break;
            case ScreenState.Playing:
                DrawPlayingOverlay();
                break;
            case ScreenState.Summary:
                DrawSummary();
                break;
        }

        FireChampionQaCapture.NotifyGuiRepaintComplete();
    }

    private void HandleScreenEntry()
    {
        if (screen == lastObservedScreen)
        {
            return;
        }

        if (screen == ScreenState.MainMenu)
        {
            mainMenuScroll = Vector2.zero;
            infoScroll = Vector2.zero;
        }
        else if (screen == ScreenState.Settings)
        {
            settingsScroll = Vector2.zero;
        }

        lastObservedScreen = screen;
    }

    private void ApplyQaLaunch(FireChampionQaScreen qaScreen)
    {
        if (qaScreen == FireChampionQaScreen.None)
        {
            return;
        }

        qaSuppressProfileSave = true;

        if (qaScreen == FireChampionQaScreen.Settings)
        {
            PrepareQaSettings(FireChampionQaLaunch.SettingsStateFromCommandLine());
            return;
        }

        if (qaScreen == FireChampionQaScreen.Network)
        {
            screen = ScreenState.Network;
            return;
        }

        if (qaScreen == FireChampionQaScreen.LocalPvp)
        {
            StartMatch(GameMode.LocalPvp);
            PrepareQaLocalPvp();
            return;
        }

        if (qaScreen == FireChampionQaScreen.Practice)
        {
            StartMatch(GameMode.Practice);
            return;
        }

        if (qaScreen == FireChampionQaScreen.Tutorial)
        {
            StartMatch(GameMode.Tutorial);
            PrepareQaTutorialStep(FireChampionQaLaunch.TutorialStepIndexFromCommandLine());
            return;
        }

        if (qaScreen == FireChampionQaScreen.Tournament)
        {
            FireChampionQaTournamentState tournamentState = FireChampionQaLaunch.TournamentStateFromCommandLine();
            if (tournamentState == FireChampionQaTournamentState.ResumeMenu || tournamentState == FireChampionQaTournamentState.RestartConfirm)
            {
                PrepareQaTournamentMenu(tournamentState == FireChampionQaTournamentState.RestartConfirm);
                return;
            }

            tournamentRound = Mathf.Clamp(tournamentRound, 0, TournamentProgression.RoundCount - 1);
            StartMatch(GameMode.Tournament);
            return;
        }

        if (qaScreen == FireChampionQaScreen.Pause)
        {
            StartMatch(GameMode.QuickAi);
            paused = true;
            return;
        }

        if (qaScreen == FireChampionQaScreen.Summary)
        {
            PrepareQaSummary(FireChampionQaLaunch.SummaryVariantFromCommandLine());
            return;
        }

        if (qaScreen == FireChampionQaScreen.PlayedSummary)
        {
            PrepareQaPlayedSummary(FireChampionQaLaunch.SummaryVariantFromCommandLine());
            return;
        }

        if (qaScreen == FireChampionQaScreen.VfxPreview)
        {
            StartMatch(GameMode.Practice);
            PrepareQaVfxPreview();
            return;
        }

        if (qaScreen == FireChampionQaScreen.QuickMatch)
        {
            StartMatch(GameMode.QuickAi);
            PrepareQaQuickMatch();
            return;
        }

        if (qaScreen == FireChampionQaScreen.AutoMatch)
        {
            StartMatch(GameMode.QuickAi);
            PrepareQaAutoMatch();
            return;
        }

        if (qaScreen == FireChampionQaScreen.NetworkWaiting)
        {
            StartMatch(GameMode.NetworkHost);
            return;
        }

        if (qaScreen == FireChampionQaScreen.NetworkConnected)
        {
            PrepareQaNetworkConnected();
        }
    }

    private void ApplyQaCourtOverride(int courtIndex)
    {
        if (courtIndex < 0 || profile == null || courts == null || courts.Length == 0)
        {
            return;
        }

        profile.selectedCourt = Mathf.Clamp(courtIndex, 0, courts.Length - 1);
    }

    private void ApplyQaCapture(FireChampionQaCaptureConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        Texture2D qaCourtTexture = courtAssets == null || profile == null
            ? null
            : courtAssets.Background(profile.selectedCourt);
        Debug.Log(
            "Fire Champion QA capture state: court=" + (profile == null ? -1 : profile.selectedCourt) +
            ", backgroundLoaded=" + (qaCourtTexture != null) +
            ", background=" + (qaCourtTexture == null ? "none" : qaCourtTexture.name));
        StartCoroutine(FireChampionQaCapture.CaptureAndMaybeQuit(config));
    }

    private void ApplyQaPerformance(FireChampionQaPerformanceConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        StartCoroutine(FireChampionQaPerformance.RunAndMaybeQuit(config));
    }

    private void ApplyQaSettingsSaveReload(FireChampionSettingsSaveReloadQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        StartCoroutine(FireChampionSettingsSaveReloadQa.RunAndMaybeQuit(config));
    }

    private void ApplyQaAutoMatchStability(FireChampionAutoMatchStabilityQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        StartMatch(GameMode.QuickAi);
        PrepareQaAutoMatch();
        StartCoroutine(FireChampionAutoMatchStabilityQa.RunAndMaybeQuit(config, CaptureAutoMatchStabilitySample));
    }

    private void PrepareQaSummary(FireChampionQaSummaryVariant variant)
    {
        if (variant == FireChampionQaSummaryVariant.TournamentFinalWin)
        {
            tournamentRound = TournamentProgression.RoundCount - 1;
            StartMatch(GameMode.Tournament);
        }
        else if (variant == FireChampionQaSummaryVariant.NetworkClient)
        {
            StartMatch(GameMode.NetworkClient);
        }
        else
        {
            StartMatch(GameMode.QuickAi);
        }

        bool playerWon = variant != FireChampionQaSummaryVariant.Loss;
        leftScore = playerWon ? rules.pointsToWin : Mathf.Max(0, rules.pointsToWin - 2);
        rightScore = playerWon ? Mathf.Max(0, rules.pointsToWin - 2) : rules.pointsToWin;
        stats.longestRally = 7;
        stats.smashWinners = playerWon ? 2 : 1;
        stats.errors = playerWon ? 3 : 6;
        stats.skillsUsed = 2;
        stats.serveFaults = 1;
        matchOver = true;
        lastMatchPlayerWon = playerWon;
        waitingForServe = false;
        qaFreezeMatch = true;
        summaryTitle = playerWon ? "胜利!" : "惜败";
        if (variant == FireChampionQaSummaryVariant.TournamentFinalWin)
        {
            summaryDetails = "QA 锦标赛终局 · 比分 " + leftScore + ":" + rightScore;
        }
        else if (variant == FireChampionQaSummaryVariant.NetworkClient)
        {
            summaryDetails = "QA 联机结算 · 比分 " + leftScore + ":" + rightScore;
        }
        else if (variant == FireChampionQaSummaryVariant.Loss)
        {
            summaryDetails = "QA 失败结算 · 比分 " + leftScore + ":" + rightScore;
        }
        else
        {
            summaryDetails = "QA 结算预览 · 比分 " + leftScore + ":" + rightScore;
        }

        screen = ScreenState.Summary;
    }

    private void PrepareQaPlayedSummary(FireChampionQaSummaryVariant variant)
    {
        bool tournamentFinal = variant == FireChampionQaSummaryVariant.TournamentFinalWin;
        bool playerWon = variant != FireChampionQaSummaryVariant.Loss;
        if (tournamentFinal)
        {
            tournamentRound = TournamentProgression.RoundCount - 1;
            profile.StartTournamentRun(TournamentProgression.RoundCount);
            profile.SetTournamentResumeRound(tournamentRound, TournamentProgression.RoundCount);
            StartMatch(GameMode.Tournament);
        }
        else
        {
            StartMatch(GameMode.QuickAi);
        }

        qaFreezeMatch = true;
        waitingForServe = false;
        paused = false;
        leftScore = playerWon ? Mathf.Max(0, rules.pointsToWin - 1) : Mathf.Max(0, rules.pointsToWin - 2);
        rightScore = playerWon ? Mathf.Max(0, rules.pointsToWin - 2) : Mathf.Max(0, rules.pointsToWin - 1);
        leftGames = tournamentFinal ? 1 : 0;
        rightGames = 0;
        lastHitter = playerWon ? Side.Left : Side.Right;
        shuttle.position = playerWon ? new Vector2(1.8f, 0.62f) : new Vector2(-1.8f, 0.62f);
        shuttle.velocity = playerWon ? new Vector2(3.2f, -2.2f) : new Vector2(-3.2f, -2.2f);
        stats.rallyHits = 6;
        stats.longestRally = 6;
        stats.smashes = 2;
        stats.skillsUsed = 1;
        stats.errors = 2;
        ScorePoint(playerWon ? Side.Left : Side.Right, tournamentFinal ? "QA 锦标赛冠军赛点" : "QA 真实流程赛点");
        qaFreezeMatch = true;
    }

    private void PrepareQaTournamentMenu(bool showRestartConfirm)
    {
        profile.StartTournamentRun(TournamentProgression.RoundCount);
        profile.SetTournamentResumeRound(Mathf.Min(1, TournamentProgression.RoundCount - 1), TournamentProgression.RoundCount);
        confirmTournamentRestart = showRestartConfirm;
        tournamentRound = profile.CurrentTournamentRound(TournamentProgression.RoundCount);
        paused = false;
        matchOver = false;
        waitingForServe = true;
        screen = ScreenState.MainMenu;
        mainMenuScroll = new Vector2(0.0f, 520.0f);
        lastObservedScreen = ScreenState.MainMenu;
    }

    private void PrepareQaSettings(FireChampionQaSettingsState settingsState)
    {
        screen = ScreenState.Settings;
        if (settingsState == FireChampionQaSettingsState.Bottom)
        {
            settingsScroll = new Vector2(0.0f, 520.0f);
            lastObservedScreen = ScreenState.Settings;
        }
    }

    private void PrepareQaNetworkConnected()
    {
        StartMatch(GameMode.NetworkHost);
        network.SeedConnectedDiagnosticsForQa("QA 已连接客机 · 诊断预览");
        qaFreezeMatch = true;
        waitingForServe = false;
        bannerTimer = 0.0f;
    }

    private void PrepareQaVfxPreview()
    {
        waitingForServe = false;
        paused = false;
        qaFreezeMatch = true;
        leftPlayer.x = -2.65f;
        leftPlayer.y = 0.72f;
        leftPlayer.vy = 3.2f;
        leftPlayer.grounded = false;
        leftPlayer.facing = 1;
        leftPlayer.energy = gameplay.energy.ultimateCost;
        leftPlayer.swingTimer = gameplay.swing.swingPoseTimer;
        rightPlayer.x = 2.65f;
        rightPlayer.y = 0.0f;
        rightPlayer.facing = -1;
        rightPlayer.energy = gameplay.energy.skillCost;
        rightPlayer.swingTimer = gameplay.swing.swingPoseTimer;
        shuttle.position = new Vector2(0.15f, 1.85f);
        shuttle.velocity = new Vector2(3.2f, -1.0f);
        shuttle.spin = 0.7f;
        vfxSystem.Clear();
        vfxSystem.SpawnHit(new Vector2(-2.2f, 1.3f), ShotType.Flat, true, ActorAccent(leftPlayer), leftPlayer.facing, gameplay.feedback);
        vfxSystem.SpawnHit(new Vector2(0.05f, 1.75f), ShotType.Smash, true, ActorAccent(rightPlayer), rightPlayer.facing, gameplay.feedback);
        vfxSystem.SpawnSkill(new Vector2(-2.65f, 0.92f), ActorAccent(leftPlayer), leftPlayer.facing, gameplay.feedback);
        vfxSystem.SpawnScore(new Vector2(2.15f, 0.42f), ActorAccent(rightPlayer), true, gameplay.feedback);
        ShowBanner("QA VFX 预览: 击球/扣杀/技能/得分反馈");
    }

    private void PrepareQaQuickMatch()
    {
        paused = false;
        GameInput serveInput = new GameInput { vertical = 1 };
        Serve(leftPlayer, serveInput);
        ShowBanner("QA 快速比赛: 自动发球烟测");
    }

    private void PrepareQaLocalPvp()
    {
        paused = false;
        qaFreezeMatch = true;
        waitingForServe = false;
        server = Side.Left;
        leftPlayer.x = -CourtHalfWidth * 0.56f;
        leftPlayer.y = GroundY;
        leftPlayer.facing = 1;
        rightPlayer.x = CourtHalfWidth * 0.56f;
        rightPlayer.y = GroundY;
        rightPlayer.facing = -1;
        shuttle.position = new Vector2(0.2f, NetHeight + 1.1f);
        shuttle.velocity = new Vector2(4.8f, 1.2f);
        shuttle.spin = 0.9f;
        ShowBanner("QA 本地双人: 双方手动输入模式");
    }

    private void PrepareQaTutorialStep(int requestedStep)
    {
        if (requestedStep < 0)
        {
            return;
        }

        int targetStep = Mathf.Clamp(requestedStep, 0, TutorialCoachData.StepCount);
        int baselineSkillUses = CurrentTutorialSkillUses();
        tutorialProgress.Reset(baselineSkillUses);
        paused = false;
        qaFreezeMatch = true;
        qaShowTutorialCoachWhileFrozen = true;
        waitingForServe = true;
        server = Side.Left;
        lastHitter = Side.Right;
        leftInput = new GameInput();
        rightInput = new GameInput();

        if (targetStep >= 1)
        {
            tutorialProgress.RecordInput(new GameInput { horizontal = 1, jumpPressed = true });
            tutorialProgress.Evaluate(true, Side.Right, baselineSkillUses);
        }

        if (targetStep >= 2)
        {
            waitingForServe = false;
            lastHitter = Side.Left;
            tutorialProgress.Evaluate(false, Side.Left, baselineSkillUses);
        }

        if (targetStep >= 3)
        {
            tutorialProgress.RecordLeftHit(ShotType.Flat);
            tutorialProgress.Evaluate(false, Side.Left, baselineSkillUses);
        }

        if (targetStep >= 4)
        {
            tutorialProgress.RecordLeftHit(ShotType.Smash);
            tutorialProgress.Evaluate(false, Side.Left, baselineSkillUses);
        }

        if (targetStep >= TutorialCoachData.StepCount && stats != null)
        {
            stats.skillsUsed = baselineSkillUses + 1;
            tutorialProgress.Evaluate(false, Side.Left, stats.skillsUsed);
        }

        waitingForServe = targetStep <= 1;
        lastHitter = targetStep >= 2 ? Side.Left : Side.Right;
        leftPlayer.x = -CourtHalfWidth * 0.52f;
        leftPlayer.y = GroundY;
        leftPlayer.facing = 1;
        leftPlayer.energy = targetStep >= 4 ? gameplay.energy.skillCost : gameplay.energy.skillCost * 0.55f;
        rightPlayer.x = CourtHalfWidth * 0.48f;
        rightPlayer.y = GroundY;
        rightPlayer.facing = -1;
        TutorialCoachStep step = tutorialProgress.CurrentStep;
        shuttle.position = step.markerWorld + new Vector2(0.28f, 0.25f);
        shuttle.velocity = Vector2.zero;
        shuttle.spin = targetStep >= 3 ? 0.8f : 0.2f;

        if (targetStep >= TutorialCoachData.StepCount)
        {
            ShowBanner("QA 教程完成: 完成提示预览");
        }
        else
        {
            ShowBanner("QA 教程步骤 " + (targetStep + 1) + "/" + TutorialCoachData.StepCount + ": " + step.title);
        }
    }

    private void PrepareQaAutoMatch()
    {
        qaAutoPlay = true;
        paused = false;
        GameInput serveInput = new GameInput { vertical = 1 };
        Serve(leftPlayer, serveInput);
        ShowBanner("QA 自动对局: 长运行烟测");
    }

    private FireChampionAutoMatchStabilitySample CaptureAutoMatchStabilitySample()
    {
        FireChampionAutoMatchStabilitySample sample = new FireChampionAutoMatchStabilitySample();
        sample.screen = screen;
        sample.mode = mode;
        sample.leftScore = leftScore;
        sample.rightScore = rightScore;
        sample.leftGames = leftGames;
        sample.rightGames = rightGames;
        sample.rallyHits = stats == null ? 0 : stats.rallyHits;
        sample.longestRally = stats == null ? 0 : stats.longestRally;
        sample.errors = stats == null ? 0 : stats.errors;
        sample.skillsUsed = stats == null ? 0 : stats.skillsUsed;
        sample.serveFaults = stats == null ? 0 : stats.serveFaults;
        sample.waitingForServe = waitingForServe;
        sample.matchOver = matchOver;
        sample.paused = paused;
        sample.qaAutoPlay = qaAutoPlay;
        sample.shuttleX = shuttle.position.x;
        sample.shuttleY = shuttle.position.y;
        sample.shuttleVx = shuttle.velocity.x;
        sample.shuttleVy = shuttle.velocity.y;
        sample.leftX = leftPlayer == null ? 0.0f : leftPlayer.x;
        sample.leftY = leftPlayer == null ? 0.0f : leftPlayer.y;
        sample.rightX = rightPlayer == null ? 0.0f : rightPlayer.x;
        sample.rightY = rightPlayer == null ? 0.0f : rightPlayer.y;
        return sample;
    }

    private void DrawMenuBackdrop()
    {
        int courtIndex = profile == null ? 0 : Mathf.Clamp(profile.selectedCourt, 0, courts.Length - 1);
        Color bg = courts[courtIndex].background;
        DrawRect(new Rect(0, 0, Screen.width, Screen.height), new Color(bg.r * 0.45f, bg.g * 0.45f, bg.b * 0.45f, 1f));
        DrawRect(new Rect(0, 0, Screen.width, Screen.height), new Color(0.012f, 0.014f, 0.016f, 0.86f));

        float bandTop = Mathf.Max(160.0f, Screen.height - 280.0f);
        DrawRect(new Rect(0, bandTop, Screen.width, Screen.height - bandTop), new Color(0.02f, 0.022f, 0.026f, 0.82f));
        DrawRect(new Rect(0, bandTop, Screen.width, 3), new Color(1f, 1f, 1f, 0.12f));

        Color accent = courts[courtIndex].accent;
        DrawRect(new Rect(0, bandTop + 56, Screen.width, 4), new Color(accent.r, accent.g, accent.b, 0.18f));
        DrawRect(new Rect(0, bandTop + 112, Screen.width, 2), new Color(1f, 1f, 1f, 0.08f));
    }

    private void DrawMainMenu()
    {
        FireChampionMenuLayout layout = FireChampionLayout.MainMenu(Screen.width, Screen.height);
        FireChampionMainMenuResult result = FireChampionMainMenuRenderer.Draw(new FireChampionMainMenuContext
        {
            pixel = pixel,
            layout = layout,
            scroll = mainMenuScroll,
            infoScroll = infoScroll,
            uiAssets = uiAssets,
            profile = profile,
            roster = roster,
            courts = courts,
            cosmetics = cosmetics,
            showAbilitiesInPvp = showAbilitiesInPvp,
            showCourtRulesInPvp = showCourtRulesInPvp,
            confirmTournamentRestart = confirmTournamentRestart,
            dataDirectory = ProfileStore.DataDirectory,
            lastStatus = ProfileStore.LastStatus
        });

        mainMenuScroll = result.scroll;
        infoScroll = result.infoScroll;
        showAbilitiesInPvp = result.showAbilitiesInPvp;
        showCourtRulesInPvp = result.showCourtRulesInPvp;
        ApplyMainMenuAction(result.action);
    }

    private void ApplyMainMenuAction(FireChampionMainMenuAction action)
    {
        if (action == FireChampionMainMenuAction.None)
        {
            return;
        }

        if (action == FireChampionMainMenuAction.SelectLeftCharacter && roster.Length > 0)
        {
            profile.selectedLeftCharacter = (profile.selectedLeftCharacter + 1) % roster.Length;
            ProfileStore.Save(profile);
        }
        else if (action == FireChampionMainMenuAction.SelectRightCharacter && roster.Length > 0)
        {
            profile.selectedRightCharacter = (profile.selectedRightCharacter + 1) % roster.Length;
            ProfileStore.Save(profile);
        }
        else if (action == FireChampionMainMenuAction.SelectLeftCosmetic && cosmetics.Length > 0)
        {
            profile.selectedLeftCosmetic = (profile.selectedLeftCosmetic + 1) % cosmetics.Length;
            ProfileStore.Save(profile);
        }
        else if (action == FireChampionMainMenuAction.SelectRightCosmetic && cosmetics.Length > 0)
        {
            profile.selectedRightCosmetic = (profile.selectedRightCosmetic + 1) % cosmetics.Length;
            ProfileStore.Save(profile);
        }
        else if (action == FireChampionMainMenuAction.SelectCourt && courts.Length > 0)
        {
            profile.selectedCourt = (profile.selectedCourt + 1) % courts.Length;
            ProfileStore.Save(profile);
        }
        else if (action == FireChampionMainMenuAction.QuickAi)
        {
            StartMatch(GameMode.QuickAi);
        }
        else if (action == FireChampionMainMenuAction.LocalPvp)
        {
            StartMatch(GameMode.LocalPvp);
        }
        else if (action == FireChampionMainMenuAction.Network)
        {
            screen = ScreenState.Network;
        }
        else if (action == FireChampionMainMenuAction.ResumeTournament)
        {
            ResumeTournamentRun();
        }
        else if (action == FireChampionMainMenuAction.RequestTournamentRestart)
        {
            confirmTournamentRestart = true;
        }
        else if (action == FireChampionMainMenuAction.ConfirmTournamentRestart || action == FireChampionMainMenuAction.NewTournament)
        {
            StartNewTournamentRun();
        }
        else if (action == FireChampionMainMenuAction.CancelTournamentRestart)
        {
            confirmTournamentRestart = false;
        }
        else if (action == FireChampionMainMenuAction.Practice)
        {
            StartMatch(GameMode.Practice);
        }
        else if (action == FireChampionMainMenuAction.Tutorial)
        {
            StartMatch(GameMode.Tutorial);
        }
        else if (action == FireChampionMainMenuAction.Settings)
        {
            screen = ScreenState.Settings;
        }
        else if (action == FireChampionMainMenuAction.Quit)
        {
            ProfileStore.Save(profile);
            Application.Quit();
        }
    }

    private void NormalizeProfile()
    {
        profile = FireChampionProfileRuntime.NormalizeProfile(
            profile,
            roster,
            courts,
            cosmetics,
            TournamentProgression.RoundCount,
            balance.ai.habitRecentWindowSamples);
    }

    private Color ActorAccent(PlayerActor player)
    {
        return FireChampionProfileRuntime.ActorAccent(player, roster, cosmetics, profile);
    }

    private void DrawSettings()
    {
        FireChampionSettingsPanelResult result = FireChampionSettingsPanelRenderer.Draw(new FireChampionSettingsPanelContext
        {
            pixel = pixel,
            scroll = settingsScroll,
            profile = profile,
            dataDirectory = ProfileStore.DataDirectory,
            lastStatus = ProfileStore.LastStatus,
            rebindTarget = rebindTarget
        });

        settingsScroll = result.scroll;
        rebindTarget = result.rebindTarget;
        ApplySettingsPanelAction(result.action);
    }

    private void ApplySettingsPanelAction(FireChampionSettingsPanelAction action)
    {
        if (action == FireChampionSettingsPanelAction.SaveSettings)
        {
            ProfileStore.Save(profile);
            ShowBanner("设置已保存");
            return;
        }

        if (action == FireChampionSettingsPanelAction.ResetAiMemory)
        {
            profile.ResetAiMemory();
            ProfileStore.Save(profile);
            ShowBanner("AI 记忆已重置");
            return;
        }

        if (action == FireChampionSettingsPanelAction.ResetKeyBindings)
        {
            profile.p1 = KeyBinding.DefaultP1();
            profile.p2 = KeyBinding.DefaultP2();
            rebindTarget = "";
            ProfileStore.Save(profile);
            return;
        }

        if (action == FireChampionSettingsPanelAction.ClearPracticeHistory)
        {
            profile.ResetPracticeHistory();
            ProfileStore.Save(profile);
            ShowBanner("练习历史已清空");
            return;
        }

        if (action == FireChampionSettingsPanelAction.MainMenu)
        {
            ProfileStore.Save(profile);
            screen = ScreenState.MainMenu;
        }
    }

    private void DrawNetworkMenu()
    {
        FireChampionNetworkMenuResult result = FireChampionNetworkMenuRenderer.Draw(new FireChampionNetworkMenuContext
        {
            pixel = pixel,
            portText = portText,
            joinIp = joinIp,
            rules = networkRules,
            tuning = balance.network,
            status = network.Status,
            diagnosticsSummary = network.Diagnostics.BuildSummary(network.IsConnected),
            connected = network.IsConnected
        });

        portText = result.portText;
        joinIp = result.joinIp;
        ApplyNetworkMenuAction(result.action);
    }

    private void ApplyNetworkMenuAction(FireChampionNetworkMenuAction action)
    {
        if (action == FireChampionNetworkMenuAction.None)
        {
            return;
        }

        if (action == FireChampionNetworkMenuAction.Host)
        {
            int port = ParsePort();
            portText = port.ToString(CultureInfo.InvariantCulture);
            network.Host(port);
            StartMatch(GameMode.NetworkHost);
            ShowBanner("主机已创建，等待客机输入 IP 加入");
            return;
        }

        if (action == FireChampionNetworkMenuAction.Join)
        {
            int port = ParsePort();
            portText = port.ToString(CultureInfo.InvariantCulture);
            network.Join(joinIp, port);
            StartMatch(GameMode.NetworkClient);
            ShowBanner("正在连接 " + FireChampionNetworkMenuRenderer.ConnectionTargetLine(joinIp, port));
            return;
        }

        if (action == FireChampionNetworkMenuAction.MainMenu)
        {
            network.Stop();
            screen = ScreenState.MainMenu;
        }
    }

    private void DrawNetworkDiagnosticsPanel()
    {
        FireChampionNetworkMenuRenderer.DrawDiagnostics(new FireChampionNetworkDiagnosticsContext
        {
            pixel = pixel,
            layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height),
            status = network.Status,
            diagnosticsSummary = network.Diagnostics.BuildSummary(network.IsConnected)
        });
    }

    private void DrawPlayingOverlay()
    {
        FireChampionPlayingOverlayLayout layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height);
        if (bannerTimer > 0.0f)
        {
            bannerTimer -= Time.deltaTime;
            FireChampionOverlayRenderer.DrawBanner(pixel, layout, banner);
        }

        if (!qaFreezeMatch && mode == GameMode.Practice)
        {
            DrawPracticeTools();
        }

        if ((!qaFreezeMatch || qaShowTutorialCoachWhileFrozen) && mode == GameMode.Tutorial)
        {
            DrawTutorialCoach();
        }

        if (!qaFreezeMatch && mode == GameMode.Tournament)
        {
            DrawTournamentPanel();
        }

        bool networkMode = mode == GameMode.NetworkHost || mode == GameMode.NetworkClient;
        bool networkWaiting = networkMode && !network.IsConnected;
        if (networkMode && !networkWaiting)
        {
            DrawNetworkDiagnosticsPanel();
        }

        if (networkWaiting)
        {
            FireChampionNetworkWaitingAction action = FireChampionOverlayRenderer.DrawNetworkWaiting(pixel, layout, network.Status, network.Diagnostics.BuildSummary(network.IsConnected));
            if (action == FireChampionNetworkWaitingAction.Cancel)
            {
                network.Stop();
                screen = ScreenState.Network;
            }
        }

        if (paused && !qaFreezeMatch)
        {
            FireChampionPauseAction action = FireChampionOverlayRenderer.DrawPause(pixel, layout);
            if (action == FireChampionPauseAction.Resume)
            {
                paused = false;
            }
            else if (action == FireChampionPauseAction.RestartMatch)
            {
                CommitPracticeSessionToProfile(true);
                BeginMatch();
                if (mode == GameMode.Practice)
                {
                    ResetPracticeDrill();
                }

                paused = false;
            }
            else if (action == FireChampionPauseAction.MainMenu)
            {
                CommitPracticeSessionToProfile(true);
                network.Stop();
                screen = ScreenState.MainMenu;
                paused = false;
            }
        }
    }

    private void DrawPracticeTools()
    {
        FireChampionPlayingOverlayLayout layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height);
        FireChampionPracticePanelResult result = FireChampionPracticePanelRenderer.Draw(new FireChampionPracticePanelContext
        {
            pixel = pixel,
            layout = layout,
            scroll = practiceToolsScroll,
            practice = gameplay.practice,
            drill = practiceDrill,
            timing = hitTimingFeedback,
            timeline = practiceShotTimeline,
            profile = profile,
            ballSpeed = sandboxBallSpeed,
            energyMultiplier = sandboxEnergy,
            feederEnabled = practiceFeeder
        });

        practiceToolsScroll = result.scroll;
        sandboxBallSpeed = result.ballSpeed;
        sandboxEnergy = result.energyMultiplier;
        practiceFeeder = result.feederEnabled;
        ApplyPracticePanelAction(result.action);
    }

    private void ApplyPracticePanelAction(FireChampionPracticePanelAction action)
    {
        if (action == FireChampionPracticePanelAction.NewTarget)
        {
            practiceDrill.RandomizeTarget(CourtHalfWidth);
            ShowBanner("练习目标已更新");
            return;
        }

        if (action == FireChampionPracticePanelAction.ResetStats)
        {
            ResetPracticeDrill();
            ShowBanner("练习统计已重置");
            return;
        }

        if (action == FireChampionPracticePanelAction.ResetBall)
        {
            BeginServe(Side.Left);
            return;
        }

        if (action == FireChampionPracticePanelAction.MainMenu)
        {
            CommitPracticeSessionToProfile(true);
            screen = ScreenState.MainMenu;
            paused = false;
        }
    }

    private void DrawTutorialCoach()
    {
        FireChampionPlayingOverlayLayout layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height);
        FireChampionTutorialPanelAction action = FireChampionTutorialPanelRenderer.Draw(new FireChampionTutorialPanelContext
        {
            pixel = pixel,
            layout = layout,
            progress = tutorialProgress,
            inputState = FireChampionInputMapper.ReadTutorialState(profile.p1),
            waitingForServe = waitingForServe,
            skillUses = CurrentTutorialSkillUses(),
            currentEnergy = leftPlayer.energy,
            maxEnergy = gameplay.energy.maxEnergy
        });
        ApplyTutorialPanelAction(action);
    }

    private void ApplyTutorialPanelAction(FireChampionTutorialPanelAction action)
    {
        if (action == FireChampionTutorialPanelAction.ResetTutorial)
        {
            ResetTutorialState();
            BeginServe(Side.Left);
            return;
        }

        if (action == FireChampionTutorialPanelAction.SkipStep)
        {
            AdvanceTutorial("已跳过当前步骤");
            return;
        }

        if (action == FireChampionTutorialPanelAction.CompleteAndMainMenu)
        {
            screen = ScreenState.MainMenu;
            paused = false;
        }
    }

    private void DrawTournamentPanel()
    {
        FireChampionPlayingOverlayLayout layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height);
        FireChampionTournamentPanelResult result = FireChampionTournamentPanelRenderer.Draw(new FireChampionTournamentPanelContext
        {
            pixel = pixel,
            layout = layout,
            scroll = tournamentPanelScroll,
            currentRound = tournamentRound,
            profile = profile
        });
        tournamentPanelScroll = result.scroll;
    }

    private void DrawSummary()
    {
        FireChampionPlayingOverlayLayout layout = FireChampionLayout.PlayingOverlay(Screen.width, Screen.height);
        FireChampionSummaryAction action = FireChampionSummaryRenderer.Draw(new FireChampionSummaryRenderContext
        {
            pixel = pixel,
            layout = layout,
            summaryTitle = summaryTitle,
            summaryDetails = summaryDetails,
            stats = stats,
            mode = mode,
            lastMatchPlayerWon = lastMatchPlayerWon,
            tournamentComplete = IsTournamentComplete()
        });
        ApplySummaryAction(action);
    }

    private void ApplySummaryAction(FireChampionSummaryAction action)
    {
        if (action == FireChampionSummaryAction.NextTournamentMatch)
        {
            tournamentRound++;
            profile.SetTournamentResumeRound(tournamentRound, TournamentProgression.RoundCount);
            ProfileStore.Save(profile);
            StartMatch(GameMode.Tournament);
        }
        else if (action == FireChampionSummaryAction.RestartTournament)
        {
            StartNewTournamentRun();
        }
        else if (action == FireChampionSummaryAction.NetworkMenu)
        {
            network.Stop();
            screen = ScreenState.Network;
        }
        else if (action == FireChampionSummaryAction.Rematch)
        {
            StartMatch(mode);
        }
        else if (action == FireChampionSummaryAction.MainMenu)
        {
            network.Stop();
            screen = ScreenState.MainMenu;
        }
    }

    private void DrawGameWorld()
    {
        scale = Mathf.Min(Screen.width / 19.5f, (Screen.height - 165.0f) / 5.7f);
        courtBottom = Screen.height - 88.0f;

        FireChampionWorldSceneRenderer.Draw(new FireChampionWorldSceneContext
        {
            world = WorldRenderContext(),
            leftPlayer = leftPlayer,
            rightPlayer = rightPlayer,
            leftAccent = ActorAccent(leftPlayer),
            rightAccent = ActorAccent(rightPlayer),
            leftRacketWorld = RacketPosition(leftPlayer),
            rightRacketWorld = RacketPosition(rightPlayer),
            vfxEvents = vfxSystem.Events,
            showServePrompt = FireChampionWorldSceneRenderer.ShouldShowServePrompt(screen, waitingForServe),
            servingSide = server,
            rightSideIsAi = rightPlayer.isAi
        });
    }

    private FireChampionWorldRenderContext WorldRenderContext()
    {
        return new FireChampionWorldRenderContext
        {
            pixel = pixel,
            discTexture = discTexture,
            courtSceneTexture = courtAssets == null ? null : courtAssets.Background(profile.selectedCourt),
            courtBackdropTexture = uiAssets == null ? null : uiAssets.CourtBadge(profile.selectedCourt),
            characterAssets = characterAssets,
            gameplay = gameplay,
            roster = roster,
            courts = courts,
            rules = rules,
            practiceDrill = practiceDrill,
            shuttle = shuttle,
            mode = mode,
            selectedCourt = profile.selectedCourt,
            tutorialStep = tutorialProgress.Step,
            scale = scale,
            courtBottom = courtBottom,
            courtHalfWidth = CourtHalfWidth,
            groundY = GroundY,
            netHeight = NetHeight,
            courtPhase = courtPhase,
            screenShakeOffset = screenShakeOffset
        };
    }

    private void DrawHud()
    {
        FireChampionHudRenderer.DrawHud(HudRenderContext());
    }

    private FireChampionHudRenderContext HudRenderContext()
    {
        return new FireChampionHudRenderContext
        {
            pixel = pixel,
            discTexture = discTexture,
            gameplay = gameplay,
            roster = roster,
            courts = courts,
            rules = rules,
            leftPlayer = leftPlayer,
            rightPlayer = rightPlayer,
            mode = mode,
            selectedCourt = profile.selectedCourt,
            leftScore = leftScore,
            rightScore = rightScore,
            leftGames = leftGames,
            rightGames = rightGames,
            courtPhase = courtPhase,
            highContrast = profile.highContrast,
            leftDisplayName = profile.nickname,
            rightDisplayName = TournamentOpponentName(),
            modeName = ModeName(mode),
            tournamentSuffix = TournamentHudSuffix(),
            networkStatus = network.Status,
            leftAccent = ActorAccent(leftPlayer),
            rightAccent = ActorAccent(rightPlayer)
        };
    }

    private string TournamentOpponentName()
    {
        if (mode == GameMode.Tournament)
        {
            return TournamentProgression.OpponentForRound(tournamentRound).displayName;
        }

        return rightPlayer.isAi ? "AI" : "P2";
    }

    private string TournamentHudSuffix()
    {
        return mode == GameMode.Tournament ? " · " + TournamentProgression.RoundLabel(tournamentRound) : "";
    }

    private void DrawEnergyBar(float x, float y, PlayerActor player)
    {
        FireChampionHudRenderer.DrawEnergyBar(HudRenderContext(), x, y, player, ActorAccent(player));
    }

    private void StartMatch(GameMode nextMode)
    {
        qaFreezeMatch = false;
        qaShowTutorialCoachWhileFrozen = false;
        qaAutoPlay = false;
        confirmTournamentRestart = false;
        mode = nextMode;
        if (mode == GameMode.NetworkClient)
        {
            networkMatchSync.Reset();
        }
        if (mode == GameMode.Tournament)
        {
            rules = balance.TournamentRules();
        }
        else if (mode == GameMode.Tutorial)
        {
            rules = balance.TutorialRules();
        }
        else if (mode == GameMode.Practice)
        {
            rules = balance.PracticeRules();
        }
        else if (mode == GameMode.LocalPvp || mode == GameMode.NetworkHost || mode == GameMode.NetworkClient)
        {
            rules = mode == GameMode.LocalPvp ? balance.StandardRules() : networkRules.Copy();
            rules.abilitiesEnabled = showAbilitiesInPvp || rules.abilitiesEnabled;
            rules.courtModifiersEnabled = showCourtRulesInPvp || rules.courtModifiersEnabled;
        }
        else
        {
            rules = balance.StandardRules();
            rules.abilitiesEnabled = true;
            rules.courtModifiersEnabled = true;
        }

        BeginMatch();
        screen = ScreenState.Playing;
        paused = false;
        matchOver = false;
        lastMatchPlayerWon = false;
        tournamentPanelScroll = Vector2.zero;
        if (mode == GameMode.Tutorial)
        {
            ResetTutorialState();
            ShowBanner("跟随教练提示完成教程");
        }
        else if (mode == GameMode.Tournament)
        {
            TournamentOpponent opponent = TournamentProgression.OpponentForRound(tournamentRound);
            ShowBanner(TournamentProgression.RoundLabel(tournamentRound) + ": 对阵 " + opponent.displayName);
        }
        else if (mode == GameMode.Practice)
        {
            ResetPracticeDrill();
            ShowBanner("自由沙盒: 练习把球打进右半场目标圈");
        }
    }

    private void StartNewTournamentRun()
    {
        confirmTournamentRestart = false;
        tournamentRound = 0;
        profile.StartTournamentRun(TournamentProgression.RoundCount);
        ProfileStore.Save(profile);
        StartMatch(GameMode.Tournament);
    }

    private void ResumeTournamentRun()
    {
        confirmTournamentRestart = false;
        if (!profile.HasActiveTournamentRun(TournamentProgression.RoundCount))
        {
            StartNewTournamentRun();
            return;
        }

        tournamentRound = profile.CurrentTournamentRound(TournamentProgression.RoundCount);
        profile.SetTournamentResumeRound(tournamentRound, TournamentProgression.RoundCount);
        ProfileStore.Save(profile);
        StartMatch(GameMode.Tournament);
    }

    private void BeginMatch()
    {
        leftScore = 0;
        rightScore = 0;
        leftGames = 0;
        rightGames = 0;
        stats = new MatchStats();
        matchOver = false;
        leftPlayer = new PlayerActor(Side.Left, profile.selectedLeftCharacter, -gameplay.court.playerSpawnX);
        int rightCharacterIndex = mode == GameMode.Tournament
            ? TournamentProgression.CharacterIndexForRound(roster, tournamentRound, profile.selectedRightCharacter)
            : profile.selectedRightCharacter;
        rightPlayer = new PlayerActor(Side.Right, rightCharacterIndex, gameplay.court.playerSpawnX);
        rightPlayer.isAi = mode == GameMode.QuickAi || mode == GameMode.Tournament || mode == GameMode.Tutorial || (mode == GameMode.Practice && practiceFeeder);
        rightPlayer.aiDifficulty = AiDifficultyForCurrentMode();
        ApplyCharacterStats(leftPlayer);
        ApplyCharacterStats(rightPlayer);
        vfxSystem.Clear();
        BeginServe(Side.Left);
    }

    private void ResetPracticeDrill()
    {
        CommitPracticeSessionToProfile(true);
        practiceDrill.Reset(CourtHalfWidth);
        hitTimingFeedback.Reset();
        practiceShotTimeline.Reset();
        practiceSessionStats.BeginNewSession();
    }

    private bool CommitPracticeSessionToProfile(bool saveImmediately)
    {
        if (mode != GameMode.Practice)
        {
            return false;
        }

        bool committed = practiceSessionStats.CommitToProfile(profile, practiceDrill, hitTimingFeedback);
        if (committed && saveImmediately)
        {
            ProfileStore.Save(profile);
        }

        return committed;
    }

    private float AiDifficultyForCurrentMode()
    {
        if (mode == GameMode.Tutorial)
        {
            return balance.ai.tutorialDifficulty;
        }

        if (mode == GameMode.Practice)
        {
            return balance.ai.practiceDifficulty;
        }

        if (mode == GameMode.Tournament)
        {
            return TournamentProgression.DifficultyForRound(tournamentRound);
        }

        return balance.ai.quickMatchDifficulty;
    }

    private void BeginGameOnly()
    {
        leftScore = 0;
        rightScore = 0;
        leftPlayer.ResetForPoint(-gameplay.court.playerSpawnX);
        rightPlayer.ResetForPoint(gameplay.court.playerSpawnX);
        BeginServe(server);
    }

    private void BeginServe(Side servingSide)
    {
        waitingForServe = true;
        server = servingSide;
        lastHitter = servingSide;
        shuttle = new ShuttleState();
        PlayerActor p = servingSide == Side.Left ? leftPlayer : rightPlayer;
        shuttle.position = RacketPosition(p);
        shuttle.velocity = Vector2.zero;
        ShowBanner((servingSide == Side.Left ? "P1" : "P2") + " 发球");
    }

    private void ReadInputs()
    {
        leftInput = FireChampionInputMapper.Read(profile.p1);
        rightInput = FireChampionInputMapper.Read(profile.p2);
    }

    private void UpdatePlayer(PlayerActor p, GameInput input, float dt)
    {
        CharacterConfig cfg = roster[p.characterIndex];
        float speed = cfg.moveSpeed;
        if (p.skillTimer > 0 && cfg.code == "DASH")
        {
            speed *= gameplay.skill.dashSpeedMultiplier;
        }
        else if (p.skillTimer > 0 && cfg.code == "HEAVY")
        {
            speed *= gameplay.skill.heavySpeedMultiplier;
        }

        if (p.ultimateTimer > 0 && cfg.code == "DASH" && rules.abilitiesEnabled)
        {
            speed *= gameplay.skill.dashUltimateSpeedMultiplier;
        }

        if (p.endLag > 0)
        {
            speed *= gameplay.skill.endLagMoveMultiplier;
            p.endLag -= dt;
        }

        p.x += input.horizontal * speed * dt;
        ClampPlayerToSide(p);

        if (input.horizontal != 0)
        {
            p.facing = input.horizontal > 0 ? 1 : -1;
        }
        else
        {
            p.facing = p.side == Side.Left ? 1 : -1;
        }

        if (input.jumpPressed && p.grounded)
        {
            p.vy = cfg.jumpForce;
            p.grounded = false;
        }

        p.vy += Gravity * dt * gameplay.court.gravityMultiplier;
        p.y += p.vy * dt;
        if (p.y <= GroundY)
        {
            p.y = GroundY;
            p.vy = 0;
            p.grounded = true;
        }

        p.swingTimer = Mathf.Max(0, p.swingTimer - dt);
        p.swingActiveTimer = Mathf.Max(0, p.swingActiveTimer - dt);
        p.swingBufferTimer = Mathf.Max(0, p.swingBufferTimer - dt);
        p.swingCooldown = Mathf.Max(0, p.swingCooldown - dt);
        p.skillTimer = Mathf.Max(0, p.skillTimer - dt);
        p.ultimateTimer = Mathf.Max(0, p.ultimateTimer - dt);
    }

    private void ClampPlayerToSide(PlayerActor p)
    {
        float minX = p.side == Side.Left ? -CourtHalfWidth + gameplay.court.playerBackMargin : gameplay.court.centerGuardMargin;
        float maxX = p.side == Side.Left ? -gameplay.court.centerGuardMargin : CourtHalfWidth - gameplay.court.playerBackMargin;
        p.x = Mathf.Clamp(p.x, minX, maxX);
    }

    private void UpdateSkill(PlayerActor p, GameInput input, float dt)
    {
        if (!rules.abilitiesEnabled || !input.skillPressed || p.skillCooldown > 0)
        {
            p.skillCooldown = Mathf.Max(0, p.skillCooldown - dt);
            return;
        }

        bool savingEnergyForHit = input.skillHeld && (input.swingPressed || p.swingActiveTimer > 0);
        if (p.energy >= gameplay.energy.ultimateCost && !savingEnergyForHit)
        {
            p.energy -= gameplay.energy.ultimateCost;
            string code = roster[p.characterIndex].code;
            p.ultimateTimer = UltimateDurationFor(code);
            p.skillCooldown = gameplay.skill.ultimateCooldown;
            stats.skillsUsed++;
            ShowBanner(roster[p.characterIndex].code + " 满能量强化");
            PlayTone(FireChampionAudioCue.Ultimate, gameplay.audio.ultimate);
            vfxSystem.SpawnSkill(new Vector2(p.x, p.y + 0.95f), ActorAccent(p), p.facing, gameplay.feedback);
        }
        else if (p.energy >= gameplay.energy.skillCost)
        {
            p.energy -= gameplay.energy.skillCost;
            string code = roster[p.characterIndex].code;
            p.skillTimer = SkillDurationFor(code);
            p.skillCooldown = gameplay.skill.skillCooldown;
            stats.skillsUsed++;
            if (code == "DASH")
            {
                p.x += p.facing * gameplay.skill.dashStepDistance;
                ClampPlayerToSide(p);
            }
            else if (code == "CORE")
            {
                p.endLag = Mathf.Max(0, p.endLag - gameplay.skill.coreEndLagReduction);
            }

            ShowBanner(roster[p.characterIndex].code + " 小技能");
            PlayTone(FireChampionAudioCue.Skill, gameplay.audio.skill);
            vfxSystem.SpawnSkill(new Vector2(p.x, p.y + 0.95f), ActorAccent(p), p.facing, gameplay.feedback);
        }
    }

    private float SkillDurationFor(string code)
    {
        if (code == "DASH") return gameplay.skill.dashSkillDuration;
        if (code == "CORE") return gameplay.skill.coreSkillDuration;
        if (code == "HEAVY") return gameplay.skill.heavySkillDuration;
        return gameplay.skill.trickSkillDuration;
    }

    private float UltimateDurationFor(string code)
    {
        return code == "DASH" ? gameplay.skill.dashUltimateDuration : gameplay.skill.defaultUltimateDuration;
    }

    private void UpdateServeOrRally(float dt)
    {
        if (waitingForServe)
        {
            PlayerActor p = server == Side.Left ? leftPlayer : rightPlayer;
            GameInput input = server == Side.Left ? leftInput : rightInput;
            shuttle.position = RacketPosition(p);
            if (input.swingPressed || ((p.isAi || qaAutoPlay) && UnityEngine.Random.value < dt * gameplay.shot.aiServeChancePerSecond))
            {
                Serve(p, input);
            }
            return;
        }

        TryHit(leftPlayer, leftInput);
        TryHit(rightPlayer, rightInput);

        Vector2 old = shuttle.position;
        float courtSpeed = CurrentCourtSpeedMultiplier();
        Vector2 wind = CurrentCourtWind();
        shuttle.velocity += new Vector2(wind.x, Gravity + wind.y) * dt;
        if (Mathf.Abs(shuttle.spin) > gameplay.court.spinActiveThreshold)
        {
            shuttle.velocity += new Vector2(shuttle.spin * gameplay.court.spinInfluenceX, Mathf.Abs(shuttle.spin) * gameplay.court.spinInfluenceY) * dt;
        }

        shuttle.velocity *= Mathf.Pow(ShuttleDrag, dt);
        shuttle.position += shuttle.velocity * dt * courtSpeed;
        shuttle.spin *= Mathf.Pow(gameplay.court.spinDecay, dt);

        if (CrossedNetTooLow(old, shuttle.position))
        {
            stats.errors++;
            ScorePoint(Opposite(lastHitter), "触网");
            return;
        }

        if (rules.outOfBounds && Mathf.Abs(shuttle.position.x) > CourtHalfWidth + gameplay.court.outOfBoundsMargin)
        {
            stats.errors++;
            ScorePoint(Opposite(lastHitter), "界外");
            return;
        }

        if (shuttle.position.y <= GroundY)
        {
            Side landedSide = shuttle.position.x < 0 ? Side.Left : Side.Right;
            stats.errors++;
            ScorePoint(Opposite(landedSide), "落地");
        }
    }

    private void Serve(PlayerActor p, GameInput input)
    {
        waitingForServe = false;
        StartSwing(p, gameplay.swing.serveActiveWindow, gameplay.swing.serveCooldown);
        lastHitter = p.side;
        int dir = p.side == Side.Left ? 1 : -1;
        float high = input.vertical > 0 ? gameplay.shot.serveHighLift : gameplay.shot.serveNormalLift;
        float forward = input.vertical < 0 ? gameplay.shot.serveDownForward : gameplay.shot.serveNormalForward;
        shuttle.velocity = new Vector2(dir * forward, high);
        shuttle.position = RacketPosition(p) + new Vector2(dir * gameplay.shot.servePositionForwardOffset, gameplay.shot.servePositionYOffset);
        stats.rallyHits = 0;
        PlayTone(FireChampionAudioCue.Serve, gameplay.audio.serve);
    }

    private void TryHit(PlayerActor p, GameInput input)
    {
        if (input.swingPressed)
        {
            p.swingBufferTimer = gameplay.swing.bufferTime;
            p.bufferedSwingVertical = input.vertical;
            p.bufferedSwingSkillHeld = input.skillHeld;
            p.bufferedSwingDropIntent = input.dropIntent;
        }

        if (p.swingBufferTimer > 0 && p.swingCooldown <= 0 && p.swingActiveTimer <= 0)
        {
            StartSwing(p, gameplay.swing.hitActiveWindow, gameplay.swing.hitCooldown);
            p.swingBufferTimer = 0;
        }

        if (p.swingActiveTimer <= 0 || p.swingConsumed)
        {
            return;
        }

        Vector2 racket = RacketPosition(p);
        CharacterConfig cfg = roster[p.characterIndex];
        float hitRadius = cfg.hitRadius;
        if (p.skillTimer > 0 && cfg.code == "CORE")
        {
            hitRadius += gameplay.swing.coreSkillHitRadiusBonus;
        }
        else if (p.skillTimer > 0 && cfg.code == "HEAVY")
        {
            hitRadius += gameplay.swing.heavySkillHitRadiusBonus;
        }
        else if (p.ultimateTimer > 0 && cfg.code == "CORE" && rules.abilitiesEnabled)
        {
            hitRadius += gameplay.swing.coreUltimateHitRadiusBonus;
        }

        float hitDistance = Vector2.Distance(shuttle.position, racket);
        if (hitDistance > hitRadius)
        {
            return;
        }

        bool goodTiming = hitDistance < hitRadius * gameplay.swing.sweetSpotRatio;
        GameInput shotInput = input;
        shotInput.vertical = p.bufferedSwingVertical;
        shotInput.skillHeld = p.bufferedSwingSkillHeld;
        shotInput.dropIntent = p.bufferedSwingDropIntent;
        ShotType shot = ChooseShotType(p, shotInput);
        ApplyShot(p, shot, goodTiming, shotInput);
        vfxSystem.SpawnHit(racket, shot, goodTiming, ActorAccent(p), p.facing, gameplay.feedback);
        if (mode == GameMode.Practice && p.side == Side.Left)
        {
            hitTimingFeedback.RecordHit(hitDistance, hitRadius, shot, goodTiming);
            practiceShotTimeline.RecordContact(shot, hitTimingFeedback.LastQualityPercent, hitTimingFeedback.LastFeedback, hitTimingFeedback.LastHint, gameplay.practice.timelineCapacity);
        }

        p.swingConsumed = true;
        p.swingActiveTimer = 0;
        if (FireChampionAiController.ShouldRecordHumanShot(mode, p.side))
        {
            profile.RecordHumanShot(true, shot, balance.ai.habitRecentWindowSamples);
        }
        stats.rallyHits++;
        stats.longestRally = Mathf.Max(stats.longestRally, stats.rallyHits);
        if (mode == GameMode.Tutorial && p.side == Side.Left)
        {
            tutorialProgress.RecordLeftHit(shot);
        }

        float hitEnergy = goodTiming ? gameplay.energy.goodHitGain : gameplay.energy.normalHitGain;
        if (cfg.code == "CORE" && goodTiming)
        {
            hitEnergy += gameplay.energy.coreGoodHitBonus;
        }

        AddEnergy(p, hitEnergy);
        if (stats.rallyHits >= gameplay.energy.longRallyHitThreshold)
        {
            AddEnergy(p, gameplay.energy.longRallyBonus);
        }

        PlayTone(shot == ShotType.Smash ? FireChampionAudioCue.SmashHit : FireChampionAudioCue.NormalHit, shot == ShotType.Smash ? gameplay.audio.smashHit : gameplay.audio.normalHit);
    }

    private ShotType ChooseShotType(PlayerActor p, GameInput input)
    {
        CharacterConfig cfg = roster[p.characterIndex];
        if (input.vertical > 0)
        {
            return ShotType.High;
        }

        if (input.dropIntent)
        {
            return ShotType.Drop;
        }

        if (input.vertical < 0 && shuttle.position.y > gameplay.shot.smashInputHeight)
        {
            return ShotType.Smash;
        }

        if (input.vertical < 0 && cfg.code == "HEAVY" && rules.abilitiesEnabled && (p.skillTimer > 0 || p.ultimateTimer > 0) && shuttle.position.y > gameplay.shot.heavySkillSmashHeight)
        {
            return ShotType.Smash;
        }

        if (cfg.code == "TRICK" && p.skillTimer > 0)
        {
            return ShotType.Drop;
        }

        return ShotType.Flat;
    }

    private void ApplyShot(PlayerActor p, ShotType shot, bool goodTiming, GameInput input)
    {
        CharacterConfig cfg = roster[p.characterIndex];
        int dir = p.side == Side.Left ? 1 : -1;
        float timing = goodTiming ? gameplay.shot.goodTimingMultiplier : gameplay.shot.weakTimingMultiplier;
        bool primedSmash = p.ultimateTimer > 0 && rules.abilitiesEnabled;
        bool empoweredSmash = rules.abilitiesEnabled && input.skillHeld && shot == ShotType.Smash && (p.energy >= gameplay.energy.ultimateCost || primedSmash);
        bool coreSkill = rules.abilitiesEnabled && cfg.code == "CORE" && p.skillTimer > 0;
        bool coreUltimate = rules.abilitiesEnabled && cfg.code == "CORE" && p.ultimateTimer > 0;
        bool dashSkill = rules.abilitiesEnabled && cfg.code == "DASH" && p.skillTimer > 0;
        bool dashUltimate = rules.abilitiesEnabled && cfg.code == "DASH" && p.ultimateTimer > 0;
        bool heavySkill = rules.abilitiesEnabled && cfg.code == "HEAVY" && p.skillTimer > 0;
        bool heavyUltimate = rules.abilitiesEnabled && cfg.code == "HEAVY" && p.ultimateTimer > 0;
        bool trickSkill = rules.abilitiesEnabled && cfg.code == "TRICK" && p.skillTimer > 0;
        bool trickUltimate = rules.abilitiesEnabled && cfg.code == "TRICK" && p.ultimateTimer > 0;
        if (empoweredSmash)
        {
            if (p.energy >= gameplay.energy.ultimateCost)
            {
                p.energy -= gameplay.energy.ultimateCost;
            }
        }

        if (shot == ShotType.High)
        {
            float forward = gameplay.shot.highForward + cfg.controlBonus + (coreSkill ? gameplay.shot.coreSkillHighForwardBonus : 0.0f) + (coreUltimate ? gameplay.shot.coreUltimateHighForwardBonus : 0.0f);
            float lift = gameplay.shot.highLift + (coreUltimate ? gameplay.shot.coreUltimateHighLiftBonus : 0.0f);
            shuttle.velocity = new Vector2(dir * forward * timing, lift * timing);
        }
        else if (shot == ShotType.Flat)
        {
            float flatSpeed = gameplay.shot.flatSpeed + cfg.controlBonus + (dashSkill ? gameplay.shot.dashSkillFlatBonus : 0.0f) + (dashUltimate ? gameplay.shot.dashUltimateFlatBonus : 0.0f);
            float flatLift = gameplay.shot.flatLift + (coreSkill ? gameplay.shot.coreSkillFlatLiftBonus : 0.0f);
            shuttle.velocity = new Vector2(dir * flatSpeed * timing, flatLift * timing);
        }
        else if (shot == ShotType.Drop)
        {
            float dropForward = trickSkill || trickUltimate ? gameplay.shot.trickDropForward : gameplay.shot.dropForward;
            float dropLift = trickSkill || trickUltimate ? gameplay.shot.trickDropLift : gameplay.shot.dropLift;
            float spin = trickSkill || trickUltimate ? gameplay.shot.trickDropSpin : gameplay.shot.dropSpin;
            if (trickUltimate)
            {
                dropForward = gameplay.shot.trickUltimateDropForward;
                dropLift = gameplay.shot.trickUltimateDropLift;
                spin = gameplay.shot.trickUltimateDropSpin;
            }

            shuttle.velocity = new Vector2(dir * dropForward * timing, dropLift);
            shuttle.spin += dir * spin;
        }
        else
        {
            float smashPower = gameplay.shot.smashPower + cfg.smashBonus + (empoweredSmash ? gameplay.shot.empoweredSmashBonus : 0.0f);
            if (heavySkill)
            {
                smashPower += gameplay.shot.heavySkillSmashBonus;
            }

            if (heavyUltimate)
            {
                smashPower += gameplay.shot.heavyUltimateSmashBonus;
            }

            if (dashSkill)
            {
                smashPower += gameplay.shot.dashSkillSmashBonus;
            }

            if (coreUltimate)
            {
                smashPower += gameplay.shot.coreUltimateSmashBonus;
            }

            smashPower *= timing;
            if (p.ultimateTimer > 0 && rules.abilitiesEnabled)
            {
                smashPower += gameplay.shot.primedUltimateSmashBonus;
                p.ultimateTimer = 0;
            }

            float distanceToNet = Mathf.Abs(p.x);
            float vertical = distanceToNet > gameplay.shot.farSmashNetDistance ? gameplay.shot.farSmashVertical : gameplay.shot.nearSmashVertical;
            if (heavySkill || heavyUltimate)
            {
                vertical += gameplay.shot.heavySmashVerticalBonus;
            }

            shuttle.velocity = new Vector2(dir * smashPower, vertical + (empoweredSmash ? gameplay.shot.empoweredSmashVerticalBonus : 0.0f));
            float lag = gameplay.shot.smashBaseEndLag + cfg.smashEndLag + (empoweredSmash ? gameplay.shot.empoweredSmashEndLag : 0.0f);
            if (heavySkill)
            {
                lag -= gameplay.shot.heavySkillEndLagReduction;
            }

            if (dashUltimate)
            {
                lag *= gameplay.shot.dashUltimateEndLagMultiplier;
            }

            p.endLag = Mathf.Max(gameplay.shot.minimumEndLag, lag);
        }

        if (cfg.code == "CORE" && coreUltimate && shot != ShotType.Smash)
        {
            shuttle.velocity *= gameplay.shot.coreUltimateNonSmashMultiplier;
            p.ultimateTimer = 0;
        }

        if (cfg.code == "TRICK" && trickUltimate && rules.abilitiesEnabled)
        {
            shuttle.spin += dir * gameplay.shot.trickUltimateSpinBonus;
            shuttle.velocity.y += gameplay.shot.trickUltimateLiftBonus;
            p.ultimateTimer = 0;
        }

        shuttle.position = RacketPosition(p) + new Vector2(dir * gameplay.shot.hitPositionForwardOffset, gameplay.shot.hitPositionYOffset);
        lastHitter = p.side;
        if (shot == ShotType.Smash)
        {
            stats.smashes++;
            TriggerScreenShake(gameplay.feedback.hitShakeMagnitude, gameplay.feedback.hitShakeDuration);
        }
    }

    private void StartSwing(PlayerActor p, float activeWindow, float cooldown)
    {
        CharacterConfig cfg = roster[p.characterIndex];
        if (rules.abilitiesEnabled && cfg.code == "DASH" && p.ultimateTimer > 0)
        {
            cooldown *= gameplay.swing.dashUltimateCooldownMultiplier;
        }
        else if (rules.abilitiesEnabled && cfg.code == "CORE" && p.skillTimer > 0)
        {
            cooldown *= gameplay.swing.coreSkillCooldownMultiplier;
        }

        p.swingTimer = gameplay.swing.swingPoseTimer;
        p.swingActiveTimer = activeWindow;
        p.swingCooldown = cooldown;
        p.swingConsumed = false;
    }

    private void UpdateEnergy(float dt)
    {
        float gain = gameplay.energy.passiveGainPerSecond * dt * (mode == GameMode.Practice || mode == GameMode.Tutorial ? sandboxEnergy : 1.0f);
        AddEnergy(leftPlayer, gain);
        AddEnergy(rightPlayer, gain);
    }

    private void AddEnergy(PlayerActor p, float amount)
    {
        p.energy = Mathf.Clamp(p.energy + amount * rules.energyMultiplier, 0, gameplay.energy.maxEnergy);
    }

    private void UpdateScreenShake(float dt)
    {
        if (!profile.screenShake || screenShakeTimer <= 0.0f)
        {
            screenShakeTimer = 0.0f;
            screenShakeMagnitude = 0.0f;
            screenShakeOffset = Vector2.zero;
            return;
        }

        screenShakeTimer = Mathf.Max(0, screenShakeTimer - dt);
        float fade = Mathf.Clamp01(screenShakeTimer / gameplay.feedback.screenShakeFadeDuration);
        screenShakeOffset = UnityEngine.Random.insideUnitCircle * screenShakeMagnitude * fade;
    }

    private void TriggerScreenShake(float magnitude, float duration)
    {
        if (!profile.screenShake)
        {
            return;
        }

        screenShakeMagnitude = Mathf.Max(screenShakeMagnitude, magnitude);
        screenShakeTimer = Mathf.Max(screenShakeTimer, duration);
    }

    private void ScorePoint(Side scorer, string reason)
    {
        if (mode == GameMode.Practice || mode == GameMode.Tutorial)
        {
            bool practiceFeedbackShown = mode == GameMode.Practice && TryEvaluatePracticeLanding(reason);
            if (mode == GameMode.Tutorial)
            {
                tutorialProgress.MarkFailure(reason);
            }

            BeginServe(Side.Left);
            if (practiceFeedbackShown)
            {
                ShowBanner(practiceDrill.LastFeedback);
            }
            else
            {
                ShowBanner((mode == GameMode.Tutorial ? "教程重置: " : "练习重置: ") + reason);
            }

            return;
        }

        if (FireChampionMatchRules.IsServeFault(stats.rallyHits, scorer, lastHitter))
        {
            stats.serveFaults++;
        }

        if (scorer == Side.Left)
        {
            leftScore++;
        }
        else
        {
            rightScore++;
        }

        bool smashWinner = lastHitter == scorer && shuttle.velocity.y < -1.0f;
        if (smashWinner)
        {
            stats.smashWinners++;
        }

        PlayTone(scorer == Side.Left ? FireChampionAudioCue.ScoreLeft : FireChampionAudioCue.ScoreRight, scorer == Side.Left ? gameplay.audio.scoreLeft : gameplay.audio.scoreRight);
        TriggerScreenShake(smashWinner ? gameplay.feedback.smashScoreShakeMagnitude : gameplay.feedback.scoreShakeMagnitude, gameplay.feedback.scoreShakeDuration);
        vfxSystem.SpawnScore(shuttle.position, scorer == Side.Left ? ActorAccent(leftPlayer) : ActorAccent(rightPlayer), smashWinner, gameplay.feedback);
        ShowBanner((scorer == Side.Left ? "P1" : "P2") + " 得分 · " + reason);

        if (FireChampionMatchRules.IsGameWon(rules, leftScore, rightScore))
        {
            leftGames++;
            FinishGameOrMatch(Side.Left);
            return;
        }

        if (FireChampionMatchRules.IsGameWon(rules, rightScore, leftScore))
        {
            rightGames++;
            FinishGameOrMatch(Side.Right);
            return;
        }

        BeginServe(scorer);
    }

    private bool TryEvaluatePracticeLanding(string reason)
    {
        if (reason != "落地")
        {
            return false;
        }

        bool evaluated = practiceDrill.TryEvaluateLanding(shuttle.position.x, lastHitter, CourtHalfWidth);
        if (evaluated)
        {
            practiceShotTimeline.RecordTargetResult(practiceDrill.LastTargetHit, practiceDrill.LastTargetMiss);
        }

        return evaluated;
    }

    private void FinishGameOrMatch(Side winner)
    {
        if (FireChampionMatchRules.ShouldStartNextGame(rules, leftGames, rightGames))
        {
            server = winner;
            BeginGameOnly();
            ShowBanner("本局结束，下一局开始");
            return;
        }

        matchOver = true;
        FireChampionMatchCompletion completion = FireChampionMatchFlow.ApplyCompletedMatch(profile, mode, tournamentRound, winner, leftScore, rightScore, leftGames, rightGames, stats);
        lastMatchPlayerWon = completion.playerWon;
        if (!qaSuppressProfileSave)
        {
            ProfileStore.Save(profile);
        }
        summaryTitle = completion.summaryTitle;
        summaryDetails = completion.summaryDetails;

        screen = ScreenState.Summary;
        if (mode == GameMode.NetworkHost)
        {
            network.SendSnapshot(CaptureSnapshot());
        }
    }

    private bool IsTournamentComplete()
    {
        return mode == GameMode.Tournament && TournamentProgression.IsFinalRound(tournamentRound);
    }

    private void UpdateTutorialProgress()
    {
        if (mode != GameMode.Tutorial)
        {
            return;
        }

        tutorialProgress.RecordInput(leftInput);
        TutorialProgressResult result = tutorialProgress.Evaluate(waitingForServe, lastHitter, CurrentTutorialSkillUses());
        if (result.advanced)
        {
            ShowBanner(result.message);
        }
    }

    private void UpdateTutorialCoachTimer(float dt)
    {
        if (mode != GameMode.Tutorial)
        {
            tutorialProgress.ClearTransientHints();
            return;
        }

        tutorialProgress.UpdateCoachTimer(dt);
    }

    private void AdvanceTutorial(string message)
    {
        TutorialProgressResult result = tutorialProgress.Advance(message);
        ShowBanner(result.message);
    }

    private void ResetTutorialState()
    {
        tutorialProgress.Reset(CurrentTutorialSkillUses());
    }

    private int CurrentTutorialSkillUses()
    {
        return stats == null ? 0 : stats.skillsUsed;
    }

    private GameInput BuildAiInput(PlayerActor ai, PlayerActor opponent, float dt)
    {
        FireChampionAiContext context = new FireChampionAiContext();
        context.tuning = balance.ai;
        context.gameplay = gameplay;
        context.rules = rules;
        context.character = roster[Mathf.Clamp(ai.characterIndex, 0, roster.Length - 1)];
        context.profile = profile;
        context.shuttle = shuttle;
        context.racketPosition = RacketPosition(ai);
        context.courtWind = CurrentCourtWind();
        context.gravity = Gravity;
        context.shuttleDrag = ShuttleDrag;
        context.courtSpeedMultiplier = CurrentCourtSpeedMultiplier();
        context.courtHalfWidth = CourtHalfWidth;
        context.bannerTimer = bannerTimer;
        context.deltaTime = dt;

        FireChampionAiDecision decision = FireChampionAiController.BuildInput(ai, opponent, context);
        if (decision.showAdaptationBanner)
        {
            ShowBanner(FireChampionAiController.AdaptationBanner);
        }

        return decision.input;
    }

    private float CurrentCourtSpeedMultiplier()
    {
        return rules.ballSpeedMultiplier * (mode == GameMode.Practice ? sandboxBallSpeed : 1.0f);
    }

    private Vector2 CurrentCourtWind()
    {
        if (!rules.courtModifiersEnabled)
        {
            return Vector2.zero;
        }

        CourtConfig court = courts[profile.selectedCourt];
        float wave = Mathf.Sin(courtPhase * court.period);
        return new Vector2(wave * court.windX, Mathf.Cos(courtPhase * court.period * 0.7f) * court.windY);
    }

    private bool CrossedNetTooLow(Vector2 oldPosition, Vector2 newPosition)
    {
        return FireChampionCourtCollision.CrossedNetTooLow(oldPosition, newPosition, NetHeight);
    }

    private Vector2 RacketPosition(PlayerActor p)
    {
        float reach = gameplay.swing.racketBaseReach + (p.swingTimer > 0 ? gameplay.swing.racketSwingReachBonus : 0.0f);
        return new Vector2(p.x + p.facing * reach, p.y + gameplay.swing.racketHeight + Mathf.Sin(p.swingTimer * gameplay.swing.racketSwingBobFrequency) * gameplay.swing.racketSwingBobAmount);
    }

    private Side Opposite(Side side)
    {
        return side == Side.Left ? Side.Right : Side.Left;
    }

    private void ApplyCharacterStats(PlayerActor p)
    {
        CharacterConfig cfg = roster[p.characterIndex];
        p.moveSpeed = cfg.moveSpeed;
        p.jumpForce = cfg.jumpForce;
        p.energy = 0.0f;
    }

    private void UpdateNetworkClient(float dt)
    {
        GameInput input = FireChampionInputMapper.Read(profile.p2);
        if (input.jumpPressed) networkJumpPulseTimer = gameplay.swing.networkJumpPulseTime;
        if (input.swingPressed) networkSwingPulseTimer = gameplay.swing.networkSwingPulseTime;
        if (input.skillPressed) networkSkillPulseTimer = gameplay.swing.networkSkillPulseTime;
        networkJumpPulseTimer = Mathf.Max(0, networkJumpPulseTimer - dt);
        networkSwingPulseTimer = Mathf.Max(0, networkSwingPulseTimer - dt);
        networkSkillPulseTimer = Mathf.Max(0, networkSkillPulseTimer - dt);
        input.jumpPressed = networkJumpPulseTimer > 0;
        input.swingPressed = networkSwingPulseTimer > 0;
        input.skillPressed = networkSkillPulseTimer > 0;
        network.SendInput(input);
        ReceiveNetworkSnapshot();
    }

    private void ReceiveNetworkSnapshot()
    {
        GameSnapshot snapshot;
        if (network.TryGetSnapshot(out snapshot))
        {
            ApplySnapshot(snapshot);
        }
    }

    private GameSnapshot CaptureSnapshot()
    {
        GameSnapshot s = new GameSnapshot();
        s.leftX = leftPlayer.x;
        s.leftY = leftPlayer.y;
        s.leftFacing = leftPlayer.facing;
        s.rightX = rightPlayer.x;
        s.rightY = rightPlayer.y;
        s.rightFacing = rightPlayer.facing;
        s.ballX = shuttle.position.x;
        s.ballY = shuttle.position.y;
        s.ballVx = shuttle.velocity.x;
        s.ballVy = shuttle.velocity.y;
        s.ballSpin = shuttle.spin;
        s.leftScore = leftScore;
        s.rightScore = rightScore;
        s.leftEnergy = leftPlayer.energy;
        s.rightEnergy = rightPlayer.energy;
        s.waitingServe = waitingForServe;
        s.server = server == Side.Left ? 0 : 1;
        s.leftGames = leftGames;
        s.rightGames = rightGames;
        s.matchOver = matchOver;
        s.summaryTitle = summaryTitle;
        s.summaryDetails = summaryDetails;
        s.leftCharacter = leftPlayer.characterIndex;
        s.rightCharacter = rightPlayer.characterIndex;
        s.selectedCourt = profile.selectedCourt;
        s.leftCosmetic = profile.selectedLeftCosmetic;
        s.rightCosmetic = profile.selectedRightCosmetic;
        s.abilitiesEnabled = rules.abilitiesEnabled;
        s.courtModifiersEnabled = rules.courtModifiersEnabled;
        s.pointsToWin = rules.pointsToWin;
        s.winBy = rules.winBy;
        s.hardCap = rules.hardCap;
        s.bestOf = rules.bestOf;
        s.outOfBounds = rules.outOfBounds;
        MatchStats safeStats = stats ?? new MatchStats();
        s.matchWinner = matchOver ? (lastMatchPlayerWon ? 0 : 1) : -1;
        s.rallyHits = safeStats.rallyHits;
        s.longestRally = safeStats.longestRally;
        s.smashes = safeStats.smashes;
        s.smashWinners = safeStats.smashWinners;
        s.errors = safeStats.errors;
        s.skillsUsed = safeStats.skillsUsed;
        s.serveFaults = safeStats.serveFaults;
        return s;
    }

    private void ApplySnapshot(GameSnapshot s)
    {
        FireChampionNetworkMatchTransition networkTransition = mode == GameMode.NetworkClient
            ? networkMatchSync.Observe(s)
            : new FireChampionNetworkMatchTransition();
        leftPlayer.x = s.leftX;
        leftPlayer.y = s.leftY;
        leftPlayer.facing = s.leftFacing;
        rightPlayer.x = s.rightX;
        rightPlayer.y = s.rightY;
        rightPlayer.facing = s.rightFacing;
        shuttle.position = new Vector2(s.ballX, s.ballY);
        shuttle.velocity = new Vector2(s.ballVx, s.ballVy);
        if (s.hasMetadata)
        {
            shuttle.spin = s.ballSpin;
            leftPlayer.characterIndex = Mathf.Clamp(s.leftCharacter, 0, roster.Length - 1);
            rightPlayer.characterIndex = Mathf.Clamp(s.rightCharacter, 0, roster.Length - 1);
            profile.selectedLeftCharacter = leftPlayer.characterIndex;
            profile.selectedRightCharacter = rightPlayer.characterIndex;
            profile.selectedCourt = Mathf.Clamp(s.selectedCourt, 0, courts.Length - 1);
            profile.selectedLeftCosmetic = Mathf.Clamp(s.leftCosmetic, 0, cosmetics.Length - 1);
            profile.selectedRightCosmetic = Mathf.Clamp(s.rightCosmetic, 0, cosmetics.Length - 1);
            rules.pointsToWin = Mathf.Max(1, s.pointsToWin);
            rules.winBy = Mathf.Max(1, s.winBy);
            rules.hardCap = Mathf.Max(rules.pointsToWin, s.hardCap);
            rules.bestOf = Mathf.Max(1, s.bestOf);
            rules.outOfBounds = s.outOfBounds;
            rules.abilitiesEnabled = s.abilitiesEnabled;
            rules.courtModifiersEnabled = s.courtModifiersEnabled;
            ApplyCharacterStats(leftPlayer);
            ApplyCharacterStats(rightPlayer);
        }

        if (s.hasMatchState)
        {
            stats = s.CreateMatchStats();
        }

        leftScore = s.leftScore;
        rightScore = s.rightScore;
        leftPlayer.energy = s.leftEnergy;
        rightPlayer.energy = s.rightEnergy;
        waitingForServe = s.waitingServe;
        server = s.server == 0 ? Side.Left : Side.Right;
        leftGames = s.leftGames;
        rightGames = s.rightGames;
        matchOver = s.matchOver;
        if (mode == GameMode.NetworkClient && networkTransition.activeMatch)
        {
            if (screen == ScreenState.Summary)
            {
                summaryTitle = "";
                summaryDetails = "";
                lastMatchPlayerWon = false;
                paused = false;
                screen = ScreenState.Playing;
            }

            return;
        }

        if (s.matchOver)
        {
            if (mode == GameMode.NetworkClient)
            {
                lastMatchPlayerWon = networkTransition.localPlayerWon;
                if (networkTransition.shouldRecordCompletion)
                {
                    FireChampionMatchCompletion completion = FireChampionMatchFlow.ApplyCompletedMatch(
                        profile,
                        GameMode.NetworkClient,
                        0,
                        networkTransition.winner,
                        leftScore,
                        rightScore,
                        leftGames,
                        rightGames,
                        stats,
                        Side.Right);
                    summaryTitle = completion.summaryTitle;
                    summaryDetails = completion.summaryDetails;
                    if (!qaSuppressProfileSave)
                    {
                        ProfileStore.Save(profile);
                    }
                }
                else
                {
                    summaryTitle = FireChampionNetworkMatchSync.LocalSummaryTitle(lastMatchPlayerWon);
                    summaryDetails = string.IsNullOrEmpty(s.summaryDetails)
                        ? "比分 " + leftScore + ":" + rightScore + "，局分 " + leftGames + ":" + rightGames + "。"
                        : s.summaryDetails;
                }
            }
            else
            {
                summaryTitle = string.IsNullOrEmpty(s.summaryTitle) ? "比赛结束" : s.summaryTitle;
                summaryDetails = string.IsNullOrEmpty(s.summaryDetails) ? "比分 " + leftScore + ":" + rightScore : s.summaryDetails;
            }

            screen = ScreenState.Summary;
        }
    }

    private void DrawPanel(float x, float y, float w, float h, Color color)
    {
        FireChampionGuiDrawing.DrawPanel(pixel, x, y, w, h, color);
    }

    private void DrawRect(Rect rect, Color color)
    {
        FireChampionGuiDrawing.DrawRect(pixel, rect, color);
    }

    private void DrawDisc(Vector2 center, float radius, Color color)
    {
        FireChampionGuiDrawing.DrawDisc(discTexture, center, radius, color);
    }

    private void DrawEllipse(Vector2 center, float radiusX, float radiusY, Color color)
    {
        FireChampionGuiDrawing.DrawEllipse(discTexture, center, radiusX, radiusY, color);
    }

    private void DrawCapsule(Vector2 a, Vector2 b, float width, Color color)
    {
        FireChampionGuiDrawing.DrawCapsule(pixel, discTexture, a, b, width, color);
    }

    private void DrawRectOutline(Rect rect, float width, Color color)
    {
        FireChampionGuiDrawing.DrawRectOutline(pixel, rect, width, color);
    }

    private void DrawLine(Vector2 a, Vector2 b, float width, Color color)
    {
        FireChampionGuiDrawing.DrawLine(pixel, a, b, width, color);
    }

    private void DrawCircle(Vector2 center, float radius, float width, Color color)
    {
        FireChampionGuiDrawing.DrawCircle(pixel, center, radius, width, color);
    }

    private void CaptureRebindKey()
    {
        if (Event.current == null || Event.current.type != EventType.KeyDown)
        {
            return;
        }

        KeyCode key;
        if (!FireChampionInputMapper.TryGetRebindKey(Event.current, out key))
        {
            return;
        }

        if (FireChampionInputMapper.Assign(profile, rebindTarget, key))
        {
            ProfileStore.Save(profile);
        }
        rebindTarget = "";
    }

    private void ShowBanner(string message)
    {
        banner = message;
        bannerTimer = gameplay.feedback.bannerDuration;
    }

    private void PlayTone(FireChampionAudioCue audioCue, BalanceToneCue cue)
    {
        if (cue == null)
        {
            return;
        }

        float volume = profile.masterVolume * cue.volumeMultiplier;
        if (audioAssets != null && audioAssets.Play(audioSource, audioCue, volume))
        {
            return;
        }

        tonePlayer.Play(audioSource, cue.frequency, cue.duration, volume);
    }

    private int ParsePort()
    {
        return FireChampionNetworkMenuRenderer.ClampPort(portText, balance.network.defaultPort, balance.network.portMin, balance.network.portMax);
    }

    private string ModeName(GameMode currentMode)
    {
        if (currentMode == GameMode.QuickAi) return "快速比赛";
        if (currentMode == GameMode.LocalPvp) return "本地双人";
        if (currentMode == GameMode.Tournament) return "火柴冠军赛";
        if (currentMode == GameMode.Practice) return "自由沙盒";
        if (currentMode == GameMode.Tutorial) return "交互教程";
        if (currentMode == GameMode.NetworkHost) return "直连主机";
        return "直连客机";
    }

    private void Space(int pixels)
    {
        GUILayout.Space(pixels);
    }
}
