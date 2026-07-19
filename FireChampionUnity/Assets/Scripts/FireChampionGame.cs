using System.Globalization;
using UnityEngine;

public sealed partial class FireChampionGame : MonoBehaviour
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
    private FireChampionCharacterAnimationAssets characterAnimationAssets;
    private FireChampionFontAssets fontAssets;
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
    private ShotType lastShot = ShotType.Flat;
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
    private int qaSoakFixtureIndex;
    private float sandboxBallSpeed = 1.0f;
    private float sandboxEnergy = 1.0f;
    private float courtPhase;
    private float screenShakeTimer;
    private float screenShakeMagnitude;
    private Vector2 screenShakeOffset;
    private Vector2 mainMenuScroll;
    private Vector2 infoScroll;
    private Vector2 settingsScroll;
    private Vector2 networkMenuScroll;
    private Vector2 practiceToolsScroll;
    private Vector2 tournamentPanelScroll;
    private readonly TutorialProgressTracker tutorialProgress = new TutorialProgressTracker();
    private readonly FireChampionNetworkMatchSync networkMatchSync = new FireChampionNetworkMatchSync();
    private readonly FireChampionGuiTheme guiTheme = new FireChampionGuiTheme();
    private readonly FireChampionInputPulseBuffer networkInputPulse = new FireChampionInputPulseBuffer();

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
        characterAnimationAssets = FireChampionCharacterAnimationAssets.Load();
        fontAssets = FireChampionFontAssets.Load();
        fontAssets.WarmUp();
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
        network = new DirectIpSession(
            balance.network.pingIntervalSeconds,
            balance.network.pingRetrySeconds,
            balance.network.disconnectTimeoutSeconds);
        StartMatch(GameMode.QuickAi);
        screen = ScreenState.MainMenu;
        ApplyQaLaunch(FireChampionQaLaunch.FromCommandLine());
        ApplyQaAnimationState(FireChampionQaLaunch.AnimationStateFromCommandLine());
        ApplyQaCapture(FireChampionQaCapture.FromCommandLine());
        ApplyQaPerformance(FireChampionQaPerformance.FromCommandLine());
        ApplyQaSettingsSaveReload(FireChampionSettingsSaveReloadQa.FromCommandLine());
        ApplyQaAutoMatchStability(FireChampionAutoMatchStabilityQa.FromCommandLine());
        ApplyQaLocalPvpFlow(FireChampionLocalPvpFlowQa.FromCommandLine());
        ApplyQaModeFlow(FireChampionModeFlowQa.FromCommandLine());
        ApplyQaNetworkPlayerFlow(FireChampionNetworkPlayerFlowQa.FromCommandLine());
        ApplyQaContinuousMatchSoak(FireChampionContinuousMatchSoakQa.FromCommandLine());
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
        tutorialProgress.Configure(gameplay.tutorial.stuckHintDelaySeconds);
    }

    private void OnDestroy()
    {
        guiTheme.Dispose();
        if (network != null)
        {
            network.Stop();
        }

        if (qaSuppressProfileSave)
        {
            return;
        }

        CommitPracticeSessionToProfile(false);
        if (!ProfileStore.Save(profile))
        {
            Debug.LogError(FireChampionProfileSaveFeedback.Message(false, "", ProfileStore.LastStatus));
        }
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
        GUISkin previousSkin = GUI.skin;
        Color previousColor = GUI.color;
        Color previousContentColor = GUI.contentColor;
        Color previousBackgroundColor = GUI.backgroundColor;
        BalanceUiThemeTuning uiTheme = gameplay == null || gameplay.visuals == null
            ? null
            : gameplay.visuals.uiTheme;
        guiTheme.Apply(
            previousSkin,
            uiTheme,
            profile != null && profile.highContrast,
            fontAssets == null ? null : fontAssets.UiFont);
        try
        {
        if (!string.IsNullOrEmpty(rebindTarget))
        {
            CaptureRebindKey();
        }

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
        finally
        {
            GUI.skin = previousSkin;
            GUI.color = previousColor;
            GUI.contentColor = previousContentColor;
            GUI.backgroundColor = previousBackgroundColor;
        }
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
            uiTheme = gameplay.visuals.uiTheme,
            highContrast = profile.highContrast,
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
            TrySaveProfile();
        }
        else if (action == FireChampionMainMenuAction.SelectRightCharacter && roster.Length > 0)
        {
            profile.selectedRightCharacter = (profile.selectedRightCharacter + 1) % roster.Length;
            TrySaveProfile();
        }
        else if (action == FireChampionMainMenuAction.SelectLeftCosmetic && cosmetics.Length > 0)
        {
            profile.selectedLeftCosmetic = (profile.selectedLeftCosmetic + 1) % cosmetics.Length;
            TrySaveProfile();
        }
        else if (action == FireChampionMainMenuAction.SelectRightCosmetic && cosmetics.Length > 0)
        {
            profile.selectedRightCosmetic = (profile.selectedRightCosmetic + 1) % cosmetics.Length;
            TrySaveProfile();
        }
        else if (action == FireChampionMainMenuAction.SelectCourt && courts.Length > 0)
        {
            profile.selectedCourt = (profile.selectedCourt + 1) % courts.Length;
            TrySaveProfile();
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
            TrySaveProfile("", false);
            Application.Quit();
        }
    }

    private bool TrySaveProfile(string successMessage = "", bool showBanner = true)
    {
        if (qaSuppressProfileSave)
        {
            return true;
        }

        bool succeeded = ProfileStore.Save(profile);
        string message = FireChampionProfileSaveFeedback.Message(succeeded, successMessage, ProfileStore.LastStatus);
        if (!succeeded)
        {
            Debug.LogError(message);
        }

        if (showBanner && (!succeeded || !string.IsNullOrWhiteSpace(successMessage)))
        {
            ShowBanner(message);
        }

        return succeeded;
    }

    private void AppendProfileSaveFailureToSummary()
    {
        string failure = FireChampionProfileSaveFeedback.Message(false, "", ProfileStore.LastStatus);
        summaryDetails = string.IsNullOrWhiteSpace(summaryDetails)
            ? failure
            : summaryDetails + "\n" + failure;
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
            TrySaveProfile("设置已保存");
            return;
        }

        if (action == FireChampionSettingsPanelAction.ResetAiMemory)
        {
            profile.ResetAiMemory();
            TrySaveProfile("AI 记忆已重置");
            return;
        }

        if (action == FireChampionSettingsPanelAction.ResetKeyBindings)
        {
            profile.p1 = KeyBinding.DefaultP1();
            profile.p2 = KeyBinding.DefaultP2();
            rebindTarget = "";
            TrySaveProfile("键位已重置");
            return;
        }

        if (action == FireChampionSettingsPanelAction.ClearPracticeHistory)
        {
            profile.ResetPracticeHistory();
            TrySaveProfile("练习历史已清空");
            return;
        }

        if (action == FireChampionSettingsPanelAction.MainMenu)
        {
            if (TrySaveProfile())
            {
                screen = ScreenState.MainMenu;
            }
        }
    }

    private void DrawNetworkMenu()
    {
        FireChampionNetworkMenuResult result = FireChampionNetworkMenuRenderer.Draw(new FireChampionNetworkMenuContext
        {
            pixel = pixel,
            scroll = networkMenuScroll,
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
        networkMenuScroll = result.scroll;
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
            FireChampionNetworkWaitingAction action = FireChampionOverlayRenderer.DrawNetworkWaiting(
                pixel,
                layout,
                network.Phase,
                network.Status,
                network.Diagnostics.BuildSummary(network.IsConnected));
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
            practiceDrill.RandomizeTarget(CourtHalfWidth, gameplay.practice);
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
            string profileBeforeAdvance = JsonUtility.ToJson(profile);
            int roundBeforeAdvance = tournamentRound;
            tournamentRound++;
            profile.SetTournamentResumeRound(tournamentRound, TournamentProgression.RoundCount);
            if (!TrySaveProfile("", false))
            {
                tournamentRound = roundBeforeAdvance;
                profile = JsonUtility.FromJson<ProfileData>(profileBeforeAdvance);
                NormalizeProfile();
                AppendProfileSaveFailureToSummary();
                return;
            }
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
            characterAnimationAssets = characterAnimationAssets,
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
        networkInputPulse.Reset();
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
        string profileBeforeRestart = JsonUtility.ToJson(profile);
        confirmTournamentRestart = false;
        tournamentRound = 0;
        profile.StartTournamentRun(TournamentProgression.RoundCount);
        if (!TrySaveProfile())
        {
            profile = JsonUtility.FromJson<ProfileData>(profileBeforeRestart);
            NormalizeProfile();
            return;
        }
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
        string profileBeforeResume = JsonUtility.ToJson(profile);
        profile.SetTournamentResumeRound(tournamentRound, TournamentProgression.RoundCount);
        if (!TrySaveProfile())
        {
            profile = JsonUtility.FromJson<ProfileData>(profileBeforeResume);
            NormalizeProfile();
            return;
        }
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
        practiceDrill.Reset(CourtHalfWidth, gameplay.practice);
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
            return TrySaveProfile();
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
        lastShot = ShotType.Flat;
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
        p.visualMoveDirection = Mathf.Clamp(input.horizontal, -1, 1);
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
            vfxSystem.SpawnSkill(new Vector2(p.x, p.y + gameplay.feedback.skillVfxWorldYOffset), ActorAccent(p), p.facing, gameplay.feedback);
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
            vfxSystem.SpawnSkill(new Vector2(p.x, p.y + gameplay.feedback.skillVfxWorldYOffset), ActorAccent(p), p.facing, gameplay.feedback);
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
            ScorePoint(Opposite(lastHitter), FireChampionRallyEndReason.Net);
            return;
        }

        if (rules.outOfBounds && Mathf.Abs(shuttle.position.x) > CourtHalfWidth + gameplay.court.outOfBoundsMargin)
        {
            stats.errors++;
            ScorePoint(Opposite(lastHitter), FireChampionRallyEndReason.Out);
            return;
        }

        if (shuttle.position.y <= GroundY)
        {
            Side landedSide = shuttle.position.x < 0 ? Side.Left : Side.Right;
            stats.errors++;
            ScorePoint(Opposite(landedSide), FireChampionRallyEndReason.Landing);
        }
    }

    private void Serve(PlayerActor p, GameInput input)
    {
        waitingForServe = false;
        StartSwing(p, gameplay.swing.serveActiveWindow, gameplay.swing.serveCooldown);
        lastHitter = p.side;
        lastShot = ShotType.Flat;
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
            hitTimingFeedback.RecordHit(hitDistance, hitRadius, shot, goodTiming, gameplay.practice.sweetSpotRadiusRatio);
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
        return FireChampionShotSelector.Resolve(
            input,
            cfg.code,
            rules.abilitiesEnabled,
            p.skillTimer > 0,
            p.ultimateTimer > 0,
            shuttle.position.y,
            gameplay.shot);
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
        lastShot = shot;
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

    private void ScorePoint(Side scorer, FireChampionRallyEndReason reason, string qaDetail = "")
    {
        string reasonText = FireChampionRallyEndReasonRules.DisplayText(reason, qaDetail);
        if (mode == GameMode.Practice || mode == GameMode.Tutorial)
        {
            bool practiceFeedbackShown = mode == GameMode.Practice && TryEvaluatePracticeLanding(reason);
            if (mode == GameMode.Tutorial)
            {
                tutorialProgress.MarkFailure(reasonText);
            }

            BeginServe(Side.Left);
            if (practiceFeedbackShown)
            {
                ShowBanner(practiceDrill.LastFeedback);
            }
            else
            {
                ShowBanner((mode == GameMode.Tutorial ? "教程重置: " : "练习重置: ") + reasonText);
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

        bool smashWinner = FireChampionMatchRules.IsSmashWinner(
            lastShot,
            lastHitter,
            scorer,
            shuttle.velocity.y,
            gameplay.shot.smashWinnerDownwardVelocity);
        if (smashWinner)
        {
            stats.smashWinners++;
        }

        PlayTone(scorer == Side.Left ? FireChampionAudioCue.ScoreLeft : FireChampionAudioCue.ScoreRight, scorer == Side.Left ? gameplay.audio.scoreLeft : gameplay.audio.scoreRight);
        TriggerScreenShake(smashWinner ? gameplay.feedback.smashScoreShakeMagnitude : gameplay.feedback.scoreShakeMagnitude, gameplay.feedback.scoreShakeDuration);
        vfxSystem.SpawnScore(shuttle.position, scorer == Side.Left ? ActorAccent(leftPlayer) : ActorAccent(rightPlayer), smashWinner, gameplay.feedback);
        ShowBanner((scorer == Side.Left ? "P1" : "P2") + " 得分 · " + reasonText);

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

    private bool TryEvaluatePracticeLanding(FireChampionRallyEndReason reason)
    {
        if (!FireChampionRallyEndReasonRules.IsPracticeLanding(reason))
        {
            return false;
        }

        bool evaluated = practiceDrill.TryEvaluateLanding(shuttle.position.x, lastHitter, CourtHalfWidth, gameplay.practice);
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
        bool profileSaveSucceeded = true;
        if (!qaSuppressProfileSave)
        {
            profileSaveSucceeded = TrySaveProfile("", false);
        }
        summaryTitle = completion.summaryTitle;
        summaryDetails = completion.summaryDetails;
        if (!profileSaveSucceeded)
        {
            AppendProfileSaveFailureToSummary();
        }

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
            ShowBanner(string.IsNullOrEmpty(decision.adaptationBannerText)
                ? FireChampionAiController.AdaptationBanner
                : decision.adaptationBannerText);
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
        return new Vector2(wave * court.windX, Mathf.Cos(courtPhase * court.period * gameplay.court.windVerticalPhaseMultiplier) * court.windY);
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
        GameInput input = ReadNetworkClientInput(dt);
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
        s.leftVy = leftPlayer.vy;
        s.leftGrounded = leftPlayer.grounded;
        s.leftSwingTimer = leftPlayer.swingTimer;
        s.leftVisualMoveDirection = leftPlayer.visualMoveDirection;
        s.rightVy = rightPlayer.vy;
        s.rightGrounded = rightPlayer.grounded;
        s.rightSwingTimer = rightPlayer.swingTimer;
        s.rightVisualMoveDirection = rightPlayer.visualMoveDirection;
        return s;
    }

    private void ApplySnapshot(GameSnapshot s)
    {
        if (!FireChampionNetworkProtocol.IsSnapshotWithinEnvelope(s))
        {
            return;
        }

        FireChampionNetworkMatchTransition networkTransition = mode == GameMode.NetworkClient
            ? networkMatchSync.Observe(s)
            : new FireChampionNetworkMatchTransition();
        leftPlayer.x = s.leftX;
        leftPlayer.y = s.leftY;
        leftPlayer.facing = s.leftFacing;
        rightPlayer.x = s.rightX;
        rightPlayer.y = s.rightY;
        rightPlayer.facing = s.rightFacing;
        if (s.hasAnimationState)
        {
            leftPlayer.vy = s.leftVy;
            leftPlayer.grounded = s.leftGrounded;
            leftPlayer.swingTimer = Mathf.Max(0.0f, s.leftSwingTimer);
            leftPlayer.visualMoveDirection = Mathf.Clamp(s.leftVisualMoveDirection, -1, 1);
            rightPlayer.vy = s.rightVy;
            rightPlayer.grounded = s.rightGrounded;
            rightPlayer.swingTimer = Mathf.Max(0.0f, s.rightSwingTimer);
            rightPlayer.visualMoveDirection = Mathf.Clamp(s.rightVisualMoveDirection, -1, 1);
        }
        else
        {
            leftPlayer.vy = 0.0f;
            leftPlayer.grounded = leftPlayer.y <= GroundY + 0.01f;
            leftPlayer.swingTimer = 0.0f;
            leftPlayer.visualMoveDirection = 0;
            rightPlayer.vy = 0.0f;
            rightPlayer.grounded = rightPlayer.y <= GroundY + 0.01f;
            rightPlayer.swingTimer = 0.0f;
            rightPlayer.visualMoveDirection = 0;
        }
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
                        if (!TrySaveProfile("", false))
                        {
                            AppendProfileSaveFailureToSummary();
                        }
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
            TrySaveProfile();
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
