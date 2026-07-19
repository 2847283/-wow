using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.Profiling;

public sealed partial class FireChampionGame : MonoBehaviour
{
    private bool qaNetworkPlayerFlowClientInput;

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

    private void ApplyQaLocalPvpFlow(FireChampionLocalPvpFlowQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        StartMatch(GameMode.LocalPvp);
        rules.abilitiesEnabled = true;
        qaFreezeMatch = true;
        StartCoroutine(RunQaLocalPvpFlow(config));
    }

    private void ApplyQaContinuousMatchSoak(FireChampionContinuousMatchSoakQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        string profileJsonBefore = JsonUtility.ToJson(profile);
        string profilePath = Path.Combine(ProfileStore.DataDirectory, ProfileStore.FileName);
        FireChampionProfileFileSetFingerprint profileFilesBefore = FireChampionContinuousMatchSoakQa.CaptureProfileFileSet(profilePath);
        StartCoroutine(FireChampionContinuousMatchSoakQa.RunAndMaybeQuit(
            config,
            roster.Length,
            courts.Length,
            CaptureContinuousMatchSoakSample,
            StartQaSoakFixture,
            result => FinalizeQaSoakIsolation(result, profileJsonBefore, profilePath, profileFilesBefore, config.quitAfterReport)));
    }

    private void ApplyQaModeFlow(FireChampionModeFlowQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        qaFreezeMatch = true;
        StartCoroutine(RunQaModeFlow(config));
    }

    private void ApplyQaNetworkPlayerFlow(FireChampionNetworkPlayerFlowQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            return;
        }

        qaSuppressProfileSave = true;
        StartCoroutine(RunQaNetworkPlayerFlow(config));
    }

    private IEnumerator RunQaNetworkPlayerFlow(FireChampionNetworkPlayerFlowQaConfig config)
    {
        FireChampionNetworkPlayerFlowQaResult result = new FireChampionNetworkPlayerFlowQaResult
        {
            role = config.role,
            reportPath = config.reportPath,
            profilePath = Path.Combine(ProfileStore.DataDirectory, ProfileStore.FileName),
            localSnapshotsWithinEnvelope = true
        };
        FireChampionProfileFileSetFingerprint filesBefore = FireChampionContinuousMatchSoakQa.CaptureProfileFileSet(result.profilePath);
        double deadline = Time.realtimeSinceStartupAsDouble + config.timeoutSeconds;

        network.Stop();
        if (config.role == FireChampionNetworkPlayerQaRole.Host)
        {
            network.HostLoopbackForQa(config.port);
            StartMatch(GameMode.NetworkHost);
            qaFreezeMatch = true;
        }
        else
        {
            network.Join(config.address, config.port);
            StartMatch(GameMode.NetworkClient);
            qaNetworkPlayerFlowClientInput = true;
        }

        while (!network.IsConnected && Time.realtimeSinceStartupAsDouble < deadline)
        {
            network.Tick();
            yield return null;
        }

        result.connected = network.IsConnected;
        result.correctMode = screen == ScreenState.Playing
            && ((config.role == FireChampionNetworkPlayerQaRole.Host && mode == GameMode.NetworkHost)
                || (config.role == FireChampionNetworkPlayerQaRole.Client && mode == GameMode.NetworkClient));

        if (result.connected && config.role == FireChampionNetworkPlayerQaRole.Host)
        {
            yield return RunQaNetworkHostFlow(result, deadline);
        }
        else if (result.connected)
        {
            yield return RunQaNetworkClientFlow(result, deadline);
        }
        else
        {
            result.failure = "connection-timeout:" + network.Status;
        }

        CaptureQaNetworkResult(result);
        result.profileSaveSuppressed = qaSuppressProfileSave;
        result.profileFilesUnchanged = FireChampionContinuousMatchSoakQa.ProfileFileSetMatches(result.profilePath, filesBefore);
        result.pathsOnFDrive = FireChampionNetworkPlayerFlowQa.IsPathOnFDrive(result.profilePath)
            && FireChampionNetworkPlayerFlowQa.IsPathOnFDrive(result.reportPath);
        result.finiteState = IsQaNetworkFiniteState();
        qaNetworkPlayerFlowClientInput = false;
        network.Stop();
        result.disconnectCleanup = !network.IsConnected && network.Phase == DirectIpConnectionPhase.Idle;
        result.finalPhase = network.Phase.ToString();
        yield return FireChampionNetworkPlayerFlowQa.WriteReportAndMaybeQuit(config, result);
    }

    private IEnumerator RunQaNetworkHostFlow(FireChampionNetworkPlayerFlowQaResult result, double deadline)
    {
        while (Time.realtimeSinceStartupAsDouble < deadline)
        {
            network.Tick();
            SendQaNetworkSnapshot(result);
            NetworkDiagnosticsSnapshot diagnostics = network.Diagnostics.Capture();
            if (diagnostics.receivedInputs >= 10
                && diagnostics.sentSnapshots >= 10
                && diagnostics.lastRoundTripMs >= 0.0)
            {
                break;
            }
            yield return new WaitForSecondsRealtime(0.05f);
        }

        int safety = Mathf.Max(16, rules.hardCap * 2);
        while (screen == ScreenState.Playing && safety-- > 0)
        {
            waitingForServe = false;
            lastHitter = Side.Left;
            shuttle.position = new Vector2(2.0f, GroundY + 0.01f);
            shuttle.velocity = new Vector2(0.0f, -4.0f);
            shuttle.spin = 0.0f;
            leftInput = new GameInput();
            rightInput = network.RemoteInput;
            UpdateServeOrRally(0.05f);
            SendQaNetworkSnapshot(result);
            yield return new WaitForSecondsRealtime(0.08f);
        }

        result.scoreAdvanced = leftScore > 0;
        result.summaryReached = screen == ScreenState.Summary && matchOver;
        result.terminalStateSynchronized = result.summaryReached
            && leftScore == 7
            && rightScore == 0
            && leftGames == 1
            && rightGames == 0;

        while (network.IsConnected && Time.realtimeSinceStartupAsDouble < deadline)
        {
            network.Tick();
            yield return new WaitForSecondsRealtime(0.05f);
        }

        result.remoteDisconnectDetected = !network.IsConnected && network.Phase == DirectIpConnectionPhase.Disconnected;
    }

    private void SendQaNetworkSnapshot(FireChampionNetworkPlayerFlowQaResult result)
    {
        GameSnapshot snapshot = CaptureSnapshot();
        string encoded = snapshot.Encode();
        GameSnapshot decoded;
        if (!FireChampionNetworkProtocol.IsSnapshotWithinEnvelope(snapshot)
            || !FireChampionNetworkProtocol.TryDecodeSnapshot(encoded, out decoded))
        {
            result.localSnapshotsWithinEnvelope = false;
            if (string.IsNullOrEmpty(result.firstInvalidSnapshot))
            {
                result.firstInvalidSnapshot = encoded;
            }
        }
        network.SendSnapshot(snapshot);
    }

    private IEnumerator RunQaNetworkClientFlow(FireChampionNetworkPlayerFlowQaResult result, double deadline)
    {
        while (Time.realtimeSinceStartupAsDouble < deadline)
        {
            if (leftScore > 0) result.scoreAdvanced = true;
            NetworkDiagnosticsSnapshot diagnostics = network.Diagnostics.Capture();
            bool terminal = screen == ScreenState.Summary && matchOver;
            if (terminal && diagnostics.lastRoundTripMs >= 0.0)
            {
                break;
            }
            yield return null;
        }

        result.summaryReached = screen == ScreenState.Summary && matchOver;
        result.terminalStateSynchronized = result.summaryReached
            && leftScore == 7
            && rightScore == 0
            && leftGames == 1
            && rightGames == 0;
    }

    private void CaptureQaNetworkResult(FireChampionNetworkPlayerFlowQaResult result)
    {
        NetworkDiagnosticsSnapshot diagnostics = network.Diagnostics.Capture();
        result.leftScore = leftScore;
        result.rightScore = rightScore;
        result.leftGames = leftGames;
        result.rightGames = rightGames;
        result.sentInputs = diagnostics.sentInputs;
        result.sentSnapshots = diagnostics.sentSnapshots;
        result.receivedInputs = diagnostics.receivedInputs;
        result.receivedSnapshots = diagnostics.receivedSnapshots;
        result.sentPings = diagnostics.sentPings;
        result.receivedPongs = diagnostics.receivedPongs;
        result.malformedPackets = diagnostics.malformedPackets;
        result.lastRoundTripMs = diagnostics.lastRoundTripMs;
        result.roundTripObserved = diagnostics.lastRoundTripMs >= 0.0 && diagnostics.receivedPongs > 0;
        result.inputTraffic = result.role == FireChampionNetworkPlayerQaRole.Host
            ? diagnostics.receivedInputs >= 10
            : diagnostics.sentInputs >= 10;
        result.snapshotTraffic = result.role == FireChampionNetworkPlayerQaRole.Host
            ? diagnostics.sentSnapshots >= 10
            : diagnostics.receivedSnapshots >= 10;
    }

    private GameInput ReadNetworkClientInput(float dt)
    {
        if (qaNetworkPlayerFlowClientInput)
        {
            int phase = Time.frameCount % 120;
            return new GameInput
            {
                horizontal = phase < 60 ? -1 : 1,
                jumpPressed = phase == 10,
                swingPressed = phase == 30,
                skillPressed = phase == 50,
                dropIntent = phase == 30
            };
        }

        GameInput input = FireChampionInputMapper.Read(profile.p2);
        return networkInputPulse.Apply(input, dt, gameplay.swing);
    }

    private bool IsQaNetworkFiniteState()
    {
        return leftPlayer != null
            && rightPlayer != null
            && IsFinite(leftPlayer.x)
            && IsFinite(leftPlayer.y)
            && IsFinite(leftPlayer.vy)
            && IsFinite(rightPlayer.x)
            && IsFinite(rightPlayer.y)
            && IsFinite(rightPlayer.vy)
            && IsFinite(shuttle.position.x)
            && IsFinite(shuttle.position.y)
            && IsFinite(shuttle.velocity.x)
            && IsFinite(shuttle.velocity.y);
    }

    private IEnumerator RunQaModeFlow(FireChampionModeFlowQaConfig config)
    {
        FireChampionModeFlowQaResult result = new FireChampionModeFlowQaResult { scope = config.scope };
        result.profilePath = Path.Combine(ProfileStore.DataDirectory, ProfileStore.FileName);
        string profileJsonBefore = JsonUtility.ToJson(profile);
        FireChampionProfileFileSetFingerprint profileFilesBefore = FireChampionContinuousMatchSoakQa.CaptureProfileFileSet(result.profilePath);
        const float step = 0.05f;

        yield return null;
        try
        {
            if (result.Includes(FireChampionModeFlowScope.Tutorial))
            {
                RunQaTutorialFlow(result, step);
            }

            if (result.Includes(FireChampionModeFlowScope.Practice))
            {
                RunQaPracticeFlow(result, step);
            }

            if (result.Includes(FireChampionModeFlowScope.Tournament))
            {
                RunQaTournamentFlow(result, step);
            }
        }
        catch (System.Exception ex)
        {
            result.failure = "exception:" + ex.GetType().Name + ":" + ex.Message;
        }

        result.profileSaveSuppressed = qaSuppressProfileSave;
        result.profileFilesUnchanged = FireChampionContinuousMatchSoakQa.ProfileFileSetMatches(result.profilePath, profileFilesBefore);
        result.finiteState = leftPlayer != null
            && rightPlayer != null
            && IsFinite(leftPlayer.x)
            && IsFinite(leftPlayer.y)
            && IsFinite(rightPlayer.x)
            && IsFinite(rightPlayer.y)
            && IsFinite(shuttle.position.x)
            && IsFinite(shuttle.position.y)
            && IsFinite(shuttle.velocity.x)
            && IsFinite(shuttle.velocity.y);

        profile = JsonUtility.FromJson<ProfileData>(profileJsonBefore);
        NormalizeProfile();
        result.profileMemoryRestored = string.Equals(JsonUtility.ToJson(profile), profileJsonBefore, System.StringComparison.Ordinal);
        screen = ScreenState.MainMenu;
        paused = false;
        qaFreezeMatch = true;
        result.finalMainMenu = screen == ScreenState.MainMenu;
        yield return FireChampionModeFlowQa.WriteReportAndMaybeQuit(config, result);
    }

    private void RunQaTutorialFlow(FireChampionModeFlowQaResult result, float step)
    {
        StartMatch(GameMode.Tutorial);
        qaFreezeMatch = true;
        result.tutorialModeStarted = mode == GameMode.Tutorial && screen == ScreenState.Playing && tutorialProgress.Step == 0;

        float leftStartX = leftPlayer.x;
        leftPlayer.y = GroundY;
        leftPlayer.vy = 0.0f;
        leftPlayer.grounded = true;
        leftInput = new GameInput { horizontal = 1, jumpPressed = true };
        UpdatePlayer(leftPlayer, leftInput, step);
        UpdateTutorialProgress();
        result.tutorialMoveJump = tutorialProgress.Step == 1 && leftPlayer.x > leftStartX && !leftPlayer.grounded;

        PrepareQaSwing(leftPlayer);
        BeginServe(Side.Left);
        leftInput = new GameInput { swingPressed = true, vertical = 1 };
        rightInput = new GameInput();
        UpdateServeOrRally(step);
        UpdateTutorialProgress();
        result.tutorialServe = tutorialProgress.Step == 2 && !waitingForServe && lastHitter == Side.Left;

        PrepareQaSwing(leftPlayer);
        waitingForServe = false;
        shuttle.position = RacketPosition(leftPlayer);
        shuttle.velocity = Vector2.zero;
        leftInput = new GameInput { swingPressed = true };
        int hitsBefore = stats.rallyHits;
        TryHit(leftPlayer, leftInput);
        UpdateTutorialProgress();
        result.tutorialFlatHit = tutorialProgress.Step == 3 && stats.rallyHits == hitsBefore + 1 && tutorialProgress.LastLeftShot == ShotType.Flat;

        PrepareQaSwing(leftPlayer);
        waitingForServe = false;
        shuttle.position = RacketPosition(leftPlayer);
        shuttle.velocity = Vector2.zero;
        leftInput = new GameInput { swingPressed = true, vertical = -1 };
        hitsBefore = stats.rallyHits;
        TryHit(leftPlayer, leftInput);
        UpdateTutorialProgress();
        result.tutorialSmash = tutorialProgress.Step == 4 && stats.rallyHits == hitsBefore + 1 && tutorialProgress.LastLeftShot == ShotType.Smash;

        int skillsBefore = stats.skillsUsed;
        leftPlayer.energy = gameplay.energy.skillCost;
        leftPlayer.skillCooldown = 0.0f;
        leftInput = new GameInput { skillPressed = true };
        UpdateSkill(leftPlayer, leftInput, step);
        UpdateTutorialProgress();
        result.tutorialSkill = stats.skillsUsed == skillsBefore + 1;
        result.tutorialCompleted = tutorialProgress.IsComplete;
        ApplyTutorialPanelAction(FireChampionTutorialPanelAction.CompleteAndMainMenu);
    }

    private void RunQaPracticeFlow(FireChampionModeFlowQaResult result, float step)
    {
        int sessionsBefore = profile.practiceSessions;
        int attemptsBefore = profile.practiceTargetAttempts;
        int targetHitsBefore = profile.practiceTargetHits;
        StartMatch(GameMode.Practice);
        qaFreezeMatch = true;
        result.practiceModeStarted = mode == GameMode.Practice && screen == ScreenState.Playing;

        PrepareQaPracticeContact();
        TryHit(leftPlayer, new GameInput { swingPressed = true });
        float firstTargetX = practiceDrill.TargetX;
        CompleteQaPracticeLanding(firstTargetX, step);
        result.practiceTargetHit = practiceDrill.LastTargetHit && practiceDrill.Hits == 1;

        PrepareQaPracticeContact();
        TryHit(leftPlayer, new GameInput { swingPressed = true, dropIntent = true });
        float missX = Mathf.Min(CourtHalfWidth - 0.1f, practiceDrill.TargetX + practiceDrill.TargetRadius + 1.0f);
        if (Mathf.Abs(missX - practiceDrill.TargetX) <= practiceDrill.TargetRadius)
        {
            missX = Mathf.Max(0.1f, practiceDrill.TargetX - practiceDrill.TargetRadius - 1.0f);
        }
        CompleteQaPracticeLanding(missX, step);

        result.practiceContact = hitTimingFeedback.Hits >= 2;
        result.practiceTargetMiss = !practiceDrill.LastTargetHit && practiceDrill.Attempts == 2;
        result.practiceTimelineRecorded = practiceShotTimeline.Count >= 2
            && practiceShotTimeline.Entries[0].targetEvaluated
            && practiceShotTimeline.Entries[1].targetEvaluated;
        ApplyPracticePanelAction(FireChampionPracticePanelAction.MainMenu);
        result.practiceProfileCommitted = profile.practiceSessions == sessionsBefore + 1
            && profile.practiceTargetAttempts == attemptsBefore + 2
            && profile.practiceTargetHits == targetHitsBefore + 1;
        result.practiceReturnedToMenu = screen == ScreenState.MainMenu;
    }

    private void PrepareQaPracticeContact()
    {
        PrepareQaSwing(leftPlayer);
        waitingForServe = false;
        lastHitter = Side.Right;
        shuttle.position = RacketPosition(leftPlayer);
        shuttle.velocity = Vector2.zero;
        shuttle.spin = 0.0f;
    }

    private void CompleteQaPracticeLanding(float landingX, float step)
    {
        waitingForServe = false;
        lastHitter = Side.Left;
        shuttle.position = new Vector2(landingX, GroundY + 0.01f);
        shuttle.velocity = new Vector2(0.0f, -4.0f);
        shuttle.spin = 0.0f;
        leftInput = new GameInput();
        rightInput = new GameInput();
        UpdateServeOrRally(step);
    }

    private void RunQaTournamentFlow(FireChampionModeFlowQaResult result, float step)
    {
        int medalsBefore = profile.tournamentMedals;
        int winsBefore = profile.totalWins;
        int championshipsBefore = profile.tournamentWins;
        int roundsBefore = profile.tournamentRoundsWon;
        StartNewTournamentRun();
        qaFreezeMatch = true;
        result.tournamentStarted = mode == GameMode.Tournament && screen == ScreenState.Playing && tournamentRound == 0;
        result.tournamentOpponentsCorrect = true;

        for (int round = 0; round < TournamentProgression.RoundCount; round++)
        {
            int expectedCharacter = TournamentProgression.CharacterIndexForRound(roster, round, profile.selectedRightCharacter);
            result.tournamentOpponentsCorrect = result.tournamentOpponentsCorrect
                && tournamentRound == round
                && rightPlayer.characterIndex == expectedCharacter;

            if (!CompleteQaTournamentRoundByLanding(step))
            {
                result.failure = "tournament-round-" + round + "-did-not-reach-summary";
                break;
            }

            result.tournamentRoundsCompleted++;
            if (round < TournamentProgression.RoundCount - 1)
            {
                ApplySummaryAction(FireChampionSummaryAction.NextTournamentMatch);
                qaFreezeMatch = true;
                if (mode == GameMode.Tournament && screen == ScreenState.Playing && tournamentRound == round + 1)
                {
                    result.tournamentTransitions++;
                }
            }
        }

        result.tournamentMedalsEarned = profile.tournamentMedals - medalsBefore;
        result.tournamentWinsEarned = profile.totalWins - winsBefore;
        result.tournamentChampionRecorded = profile.tournamentWins == championshipsBefore + 1
            && profile.tournamentRoundsWon == roundsBefore + TournamentProgression.RoundCount;
        result.tournamentRunCleared = !profile.tournamentRunActive;
        ApplySummaryAction(FireChampionSummaryAction.MainMenu);
        result.tournamentReturnedToMenu = screen == ScreenState.MainMenu;
    }

    private bool CompleteQaTournamentRoundByLanding(float step)
    {
        int safety = Mathf.Max(32, rules.hardCap * rules.bestOf * 2);
        leftInput = new GameInput();
        rightInput = new GameInput();
        while (screen == ScreenState.Playing && safety-- > 0)
        {
            waitingForServe = false;
            lastHitter = Side.Left;
            shuttle.position = new Vector2(2.0f, GroundY + 0.01f);
            shuttle.velocity = new Vector2(0.0f, -4.0f);
            shuttle.spin = 0.0f;
            UpdateServeOrRally(step);
        }

        return screen == ScreenState.Summary && matchOver && lastMatchPlayerWon;
    }

    private IEnumerator RunQaLocalPvpFlow(FireChampionLocalPvpFlowQaConfig config)
    {
        FireChampionLocalPvpFlowQaResult result = new FireChampionLocalPvpFlowQaResult();
        result.profilePath = Path.Combine(ProfileStore.DataDirectory, ProfileStore.FileName);
        FireChampionFileFingerprint profileBefore = FireChampionLocalPvpFlowQa.CaptureFile(result.profilePath);
        const float step = 0.05f;

        yield return null;
        try
        {
            result.modeCorrect = mode == GameMode.LocalPvp && screen == ScreenState.Playing;
            result.twoHumanPlayers = leftPlayer != null && rightPlayer != null && !leftPlayer.isAi && !rightPlayer.isAi;
            result.abilitiesEnabled = rules != null && rules.abilitiesEnabled;

            float leftStartX = leftPlayer.x;
            float rightStartX = rightPlayer.x;
            UpdatePlayer(leftPlayer, new GameInput { horizontal = 1 }, step);
            UpdatePlayer(rightPlayer, new GameInput { horizontal = -1 }, step);
            result.leftMoved = leftPlayer.x > leftStartX;
            result.rightMoved = rightPlayer.x < rightStartX;

            leftPlayer.y = GroundY;
            leftPlayer.vy = 0.0f;
            leftPlayer.grounded = true;
            rightPlayer.y = GroundY;
            rightPlayer.vy = 0.0f;
            rightPlayer.grounded = true;
            UpdatePlayer(leftPlayer, new GameInput { jumpPressed = true }, step);
            UpdatePlayer(rightPlayer, new GameInput { jumpPressed = true }, step);
            result.leftJumped = !leftPlayer.grounded && leftPlayer.y > GroundY && leftPlayer.vy > 0.0f;
            result.rightJumped = !rightPlayer.grounded && rightPlayer.y > GroundY && rightPlayer.vy > 0.0f;

            int skillsBefore = stats.skillsUsed;
            leftPlayer.energy = gameplay.energy.skillCost;
            leftPlayer.skillCooldown = 0.0f;
            UpdateSkill(leftPlayer, new GameInput { skillPressed = true }, step);
            result.leftSkillUsed = stats.skillsUsed == skillsBefore + 1 && leftPlayer.energy < gameplay.energy.skillCost;
            skillsBefore = stats.skillsUsed;
            rightPlayer.energy = gameplay.energy.skillCost;
            rightPlayer.skillCooldown = 0.0f;
            UpdateSkill(rightPlayer, new GameInput { skillPressed = true }, step);
            result.rightSkillUsed = stats.skillsUsed == skillsBefore + 1 && rightPlayer.energy < gameplay.energy.skillCost;
            leftPlayer.skillTimer = 0.0f;
            rightPlayer.skillTimer = 0.0f;

            PrepareQaSwing(leftPlayer);
            BeginServe(Side.Left);
            leftInput = new GameInput { swingPressed = true, vertical = 1 };
            rightInput = new GameInput();
            UpdateServeOrRally(step);
            result.leftServed = !waitingForServe && lastHitter == Side.Left && shuttle.velocity.x > 0.0f;

            PrepareQaSwing(rightPlayer);
            BeginServe(Side.Right);
            leftInput = new GameInput();
            rightInput = new GameInput { swingPressed = true, vertical = 1 };
            UpdateServeOrRally(step);
            result.rightServed = !waitingForServe && lastHitter == Side.Right && shuttle.velocity.x < 0.0f;

            PrepareQaSwing(leftPlayer);
            waitingForServe = false;
            shuttle.position = RacketPosition(leftPlayer);
            shuttle.velocity = Vector2.zero;
            shuttle.spin = 0.0f;
            leftInput = new GameInput { swingPressed = true };
            int hitsBefore = stats.rallyHits;
            ShotType leftShot = ChooseShotType(leftPlayer, leftInput);
            TryHit(leftPlayer, leftInput);
            result.leftFlatHit = leftShot == ShotType.Flat
                && stats.rallyHits == hitsBefore + 1
                && lastHitter == Side.Left
                && shuttle.velocity.x > 0.0f;

            PrepareQaSwing(rightPlayer);
            waitingForServe = false;
            shuttle.position = RacketPosition(rightPlayer);
            shuttle.velocity = Vector2.zero;
            shuttle.spin = 0.0f;
            rightInput = new GameInput { swingPressed = true, dropIntent = true };
            hitsBefore = stats.rallyHits;
            ShotType rightShot = ChooseShotType(rightPlayer, rightInput);
            TryHit(rightPlayer, rightInput);
            result.rightDropHit = rightShot == ShotType.Drop
                && stats.rallyHits == hitsBefore + 1
                && lastHitter == Side.Right
                && shuttle.velocity.x < 0.0f
                && shuttle.spin < 0.0f;

            leftInput = new GameInput();
            rightInput = new GameInput();
            int scoringSteps = 0;
            while (screen == ScreenState.Playing && scoringSteps < rules.hardCap + 2)
            {
                int scoreBefore = leftScore;
                waitingForServe = false;
                lastHitter = Side.Left;
                shuttle.position = new Vector2(2.0f, GroundY + 0.01f);
                shuttle.velocity = new Vector2(0.0f, -4.0f);
                shuttle.spin = 0.0f;
                UpdateServeOrRally(step);
                result.scoreAdvanced = result.scoreAdvanced || leftScore > scoreBefore;
                scoringSteps++;
            }

            result.matchCompletedByScoring = matchOver && leftGames == 1 && leftScore >= rules.pointsToWin;
            result.summaryReached = screen == ScreenState.Summary;
        }
        catch (System.Exception ex)
        {
            result.failure = "exception:" + ex.GetType().Name + ":" + ex.Message;
        }

        result.profileSaveSuppressed = qaSuppressProfileSave;
        result.profileFileUnchanged = FireChampionLocalPvpFlowQa.FileMatches(result.profilePath, profileBefore);
        result.finiteState = IsFinite(leftPlayer.x)
            && IsFinite(leftPlayer.y)
            && IsFinite(rightPlayer.x)
            && IsFinite(rightPlayer.y)
            && IsFinite(shuttle.position.x)
            && IsFinite(shuttle.position.y)
            && IsFinite(shuttle.velocity.x)
            && IsFinite(shuttle.velocity.y);
        result.finalLeftScore = leftScore;
        result.finalRightScore = rightScore;
        result.finalLeftGames = leftGames;
        result.finalRightGames = rightGames;
        result.finalScreen = screen;
        result.finalMode = mode;

        yield return FireChampionLocalPvpFlowQa.WriteReportAndMaybeQuit(config, result);
    }

    private static void PrepareQaSwing(PlayerActor player)
    {
        player.swingTimer = 0.0f;
        player.swingActiveTimer = 0.0f;
        player.swingBufferTimer = 0.0f;
        player.swingCooldown = 0.0f;
        player.swingConsumed = false;
        player.bufferedSwingVertical = 0;
        player.bufferedSwingSkillHeld = false;
        player.bufferedSwingDropIntent = false;
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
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
        ScorePoint(
            playerWon ? Side.Left : Side.Right,
            FireChampionRallyEndReason.Qa,
            tournamentFinal ? "QA 锦标赛冠军赛点" : "QA 真实流程赛点");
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

    private void ApplyQaAnimationState(FireChampionQaAnimationState animationState)
    {
        if (animationState == FireChampionQaAnimationState.Default || leftPlayer == null || rightPlayer == null)
        {
            return;
        }

        qaFreezeMatch = true;
        waitingForServe = false;
        PlayerActor[] players = { leftPlayer, rightPlayer };
        for (int i = 0; i < players.Length; i++)
        {
            PlayerActor player = players[i];
            player.y = GroundY;
            player.vy = 0.0f;
            player.grounded = true;
            player.swingTimer = 0.0f;
            player.visualMoveDirection = 0;

            if (animationState == FireChampionQaAnimationState.Footwork)
            {
                player.visualMoveDirection = player.facing >= 0 ? 1 : -1;
            }
            else if (animationState == FireChampionQaAnimationState.Airborne)
            {
                player.y = GroundY + 0.78f;
                player.vy = 2.5f;
                player.grounded = false;
            }
            else if (animationState == FireChampionQaAnimationState.Swing)
            {
                player.swingTimer = gameplay.swing.swingPoseTimer * 0.65f;
            }
        }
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

    private void StartQaSoakFixture(int fixtureIndex)
    {
        FireChampionSoakFixture fixture = FireChampionContinuousMatchSoakQa.Fixture(fixtureIndex, roster.Length, courts.Length);
        qaSoakFixtureIndex = fixture.index;
        profile.selectedLeftCharacter = fixture.leftRole;
        profile.selectedRightCharacter = fixture.rightRole;
        profile.selectedCourt = fixture.court;
        StartMatch(GameMode.QuickAi);
        PrepareQaAutoMatch();
        ShowBanner("QA 自动对局: 第 " + (fixture.index + 1) + " 场");
    }

    private FireChampionContinuousMatchSoakSample CaptureContinuousMatchSoakSample()
    {
        FireChampionContinuousMatchSoakSample sample = new FireChampionContinuousMatchSoakSample();
        sample.screen = screen;
        sample.mode = mode;
        sample.fixtureIndex = qaSoakFixtureIndex;
        sample.leftRole = leftPlayer == null ? -1 : leftPlayer.characterIndex;
        sample.rightRole = rightPlayer == null ? -1 : rightPlayer.characterIndex;
        sample.court = profile == null ? -1 : profile.selectedCourt;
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
        sample.profileSaveSuppressed = qaSuppressProfileSave;
        sample.runtimeReady = profile != null && leftPlayer != null && rightPlayer != null && stats != null;
        sample.courtHalfWidth = CourtHalfWidth;
        sample.groundY = GroundY;
        sample.shuttleX = shuttle.position.x;
        sample.shuttleY = shuttle.position.y;
        sample.shuttleVx = shuttle.velocity.x;
        sample.shuttleVy = shuttle.velocity.y;
        sample.leftX = leftPlayer == null ? 0.0f : leftPlayer.x;
        sample.leftY = leftPlayer == null ? 0.0f : leftPlayer.y;
        sample.rightX = rightPlayer == null ? 0.0f : rightPlayer.x;
        sample.rightY = rightPlayer == null ? 0.0f : rightPlayer.y;
        sample.allocatedMemoryBytes = Profiler.GetTotalAllocatedMemoryLong();
        return sample;
    }

    private void FinalizeQaSoakIsolation(
        FireChampionContinuousMatchSoakQaResult result,
        string profileJsonBefore,
        string profilePath,
        FireChampionProfileFileSetFingerprint profileFilesBefore,
        bool quitAfterReport)
    {
        bool fileUnchanged = FireChampionContinuousMatchSoakQa.ProfileFileSetMatches(profilePath, profileFilesBefore);
        ProfileData restored = JsonUtility.FromJson<ProfileData>(profileJsonBefore);
        profile = restored;
        NormalizeProfile();
        bool memoryRestored = string.Equals(JsonUtility.ToJson(profile), profileJsonBefore, System.StringComparison.Ordinal);
        result.SetProfileIsolation(qaSuppressProfileSave, fileUnchanged, memoryRestored);
        if (!quitAfterReport)
        {
            qaSuppressProfileSave = false;
            StartMatch(GameMode.QuickAi);
            screen = ScreenState.MainMenu;
        }
    }
}
