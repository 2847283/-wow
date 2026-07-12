#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using UnityEditor;
using UnityEngine;

public static class FireChampionProjectValidator
{
    private const string ScenePath = "Assets/Scenes/FireChampion.unity";
    private const string BalanceAssetPath = "Assets/Resources/FireChampion/Data/fire_champion_balance.json";
    private const string AssetSourcesPath = "Assets/Resources/FireChampion/ASSET_SOURCES.md";

    private static readonly string[] RequiredUiResources =
    {
        "FireChampion/UI/logo_fire_champion",
        "FireChampion/UI/role_core",
        "FireChampion/UI/role_dash",
        "FireChampion/UI/role_heavy",
        "FireChampion/UI/role_trick",
        "FireChampion/UI/court_dojo",
        "FireChampion/UI/court_rooftop",
        "FireChampion/UI/court_future"
    };

    [MenuItem("Fire Champion/Validate Project")]
    public static void ValidateOrThrow()
    {
        List<string> errors = new List<string>();
        ValidateAssets(errors);
        ValidateQaLaunch(errors);
        ValidatePerformanceMetrics(errors);
        ValidateNetworkMatchSync(errors);
        ValidateLayout(errors);
        ValidateBalance(errors);
        ValidateMatchRules(errors);
        ValidateProfileProgression(errors);
        ValidateProfileRuntime(errors);
        ValidateProfilePersistence(errors);
        ValidateSettingsSaveReloadQa(errors);
        ValidateAutoMatchStabilityQa(errors);
        ValidateAiController(errors);
        ValidateAiSimulation(errors);
        FireChampionBalanceConfig vfxBalance = FireChampionBalanceConfig.Load();
        if (vfxBalance != null && vfxBalance.gameplay != null)
        {
            ValidateVfxSystem(errors, vfxBalance.gameplay.feedback);
        }
        ValidateSummaryRenderer(errors);
        ValidatePracticeShotTimeline(errors);
        ValidatePracticePanelRenderer(errors);
        ValidateTutorialPanelRenderer(errors);
        ValidateTournamentPanelRenderer(errors);
        ValidateSettingsPanelRenderer(errors);
        ValidateMainMenuRenderer(errors);
        ValidateNetworkMenuRenderer(errors);
        ValidateWorldSceneRenderer(errors);
        ValidateHudRenderer(errors);
        ValidateTutorialProgress(errors);
        ValidateMatchFlow(errors);
        ValidateNetworkLoopback(errors);

        if (errors.Count > 0)
        {
            throw new Exception("Fire Champion project validation failed:\n- " + string.Join("\n- ", errors.ToArray()));
        }

        Debug.Log("Fire Champion project validation passed.");
    }

    private static void ValidateQaLaunch(List<string> errors)
    {
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "settings" }) == FireChampionQaScreen.Settings,
            "QA launch check failed: settings argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "network-waiting" }) == FireChampionQaScreen.NetworkWaiting,
            "QA launch check failed: network-waiting argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "network-connected" }) == FireChampionQaScreen.NetworkConnected,
            "QA launch check failed: network-connected argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "local-pvp" }) == FireChampionQaScreen.LocalPvp,
            "QA launch check failed: local-pvp argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { "-firechampion-qa-screen=summary" }) == FireChampionQaScreen.Summary,
            "QA launch check failed: inline summary argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "played-summary" }) == FireChampionQaScreen.PlayedSummary,
            "QA launch check failed: played-summary argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "vfx-preview" }) == FireChampionQaScreen.VfxPreview,
            "QA launch check failed: vfx-preview argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "quick-ai" }) == FireChampionQaScreen.QuickMatch,
            "QA launch check failed: quick-ai argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "auto-match" }) == FireChampionQaScreen.AutoMatch,
            "QA launch check failed: auto-match argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.Parse(new[] { FireChampionQaLaunch.ArgumentName, "unknown" }) == FireChampionQaScreen.None,
            "QA launch check failed: unknown argument should be ignored.");
        Require(errors,
            FireChampionQaLaunch.ParseCourtIndex(new[] { FireChampionQaLaunch.CourtArgumentName, "dojo" }) == 0,
            "QA court check failed: dojo argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseCourtIndex(new[] { FireChampionQaLaunch.CourtArgumentName, "rooftop" }) == 1,
            "QA court check failed: rooftop argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseCourtIndex(new[] { "-firechampion-qa-court=future" }) == 2,
            "QA court check failed: inline future argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseCourtIndex(new[] { FireChampionQaLaunch.CourtArgumentName, "99" }) == 99,
            "QA court check failed: numeric court argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseCourtIndex(new[] { FireChampionQaLaunch.CourtArgumentName, "unknown" }) == -1,
            "QA court check failed: unknown argument should be ignored.");
        Require(errors,
            FireChampionQaLaunch.ParseSummaryVariant(new[] { FireChampionQaLaunch.SummaryArgumentName, "loss" }) == FireChampionQaSummaryVariant.Loss,
            "QA summary check failed: loss argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseSummaryVariant(new[] { "-firechampion-qa-summary=tournament-final" }) == FireChampionQaSummaryVariant.TournamentFinalWin,
            "QA summary check failed: inline tournament-final argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseSummaryVariant(new[] { FireChampionQaLaunch.SummaryArgumentName, "network-client" }) == FireChampionQaSummaryVariant.NetworkClient,
            "QA summary check failed: network-client argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseSummaryVariant(new[] { FireChampionQaLaunch.SummaryArgumentName, "unknown" }) == FireChampionQaSummaryVariant.Win,
            "QA summary check failed: unknown argument should fall back to win.");
        Require(errors,
            FireChampionQaLaunch.ParseRoleIndex(new[] { FireChampionQaLaunch.LeftRoleArgumentName, "heavy" }, FireChampionQaLaunch.LeftRoleArgumentName) == 2,
            "QA role check failed: heavy left-role argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseRoleIndex(new[] { "-firechampion-qa-right-role=trick" }, FireChampionQaLaunch.RightRoleArgumentName) == 3,
            "QA role check failed: inline trick right-role argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseRoleIndex(new[] { FireChampionQaLaunch.LeftRoleArgumentName, "99" }, FireChampionQaLaunch.LeftRoleArgumentName) == 99,
            "QA role check failed: numeric role argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseRoleIndex(new[] { FireChampionQaLaunch.LeftRoleArgumentName, "unknown" }, FireChampionQaLaunch.LeftRoleArgumentName) == -1,
            "QA role check failed: unknown role argument should be ignored.");
        Require(errors,
            FireChampionQaLaunch.ParseTutorialStepIndex(new[] { FireChampionQaLaunch.TutorialStepArgumentName, "5" }) == 4,
            "QA tutorial-step check failed: numeric step should parse as one-based.");
        Require(errors,
            FireChampionQaLaunch.ParseTutorialStepIndex(new[] { "-firechampion-qa-tutorial-step=smash" }) == 3,
            "QA tutorial-step check failed: inline smash step did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseTutorialStepIndex(new[] { FireChampionQaLaunch.TutorialStepArgumentName, "complete" }) == TutorialCoachData.StepCount,
            "QA tutorial-step check failed: completion step did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseTutorialStepIndex(new[] { FireChampionQaLaunch.TutorialStepArgumentName, "unknown" }) == -1,
            "QA tutorial-step check failed: unknown tutorial step should be ignored.");
        Require(errors,
            FireChampionQaLaunch.ParseTournamentState(new[] { FireChampionQaLaunch.TournamentStateArgumentName, "resume-menu" }) == FireChampionQaTournamentState.ResumeMenu,
            "QA tournament-state check failed: resume-menu argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseTournamentState(new[] { "-firechampion-qa-tournament-state=restart-confirm" }) == FireChampionQaTournamentState.RestartConfirm,
            "QA tournament-state check failed: inline restart-confirm argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseTournamentState(new[] { FireChampionQaLaunch.TournamentStateArgumentName, "unknown" }) == FireChampionQaTournamentState.Match,
            "QA tournament-state check failed: unknown tournament state should fall back to match.");
        Require(errors,
            FireChampionQaLaunch.ParseSettingsState(new[] { FireChampionQaLaunch.SettingsStateArgumentName, "bottom" }) == FireChampionQaSettingsState.Bottom,
            "QA settings-state check failed: bottom argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseSettingsState(new[] { "-firechampion-qa-settings-state=profile" }) == FireChampionQaSettingsState.Bottom,
            "QA settings-state check failed: inline profile argument did not parse.");
        Require(errors,
            FireChampionQaLaunch.ParseSettingsState(new[] { FireChampionQaLaunch.SettingsStateArgumentName, "unknown" }) == FireChampionQaSettingsState.Top,
            "QA settings-state check failed: unknown settings state should fall back to top.");

        FireChampionQaCaptureConfig capture = FireChampionQaCapture.Parse(new[] { FireChampionQaCapture.CaptureArgumentName, "qa.png", FireChampionQaCapture.DelayArgumentName, "0.25", FireChampionQaCapture.QuitAfterCaptureArgumentName });
        Require(errors,
            capture.IsRequested && capture.outputPath.EndsWith("qa.png", StringComparison.OrdinalIgnoreCase),
            "QA capture check failed: screenshot path argument did not parse.");
        Require(errors,
            Mathf.Abs(capture.delaySeconds - 0.25f) < 0.001f,
            "QA capture check failed: delay argument did not parse.");
        Require(errors,
            capture.quitAfterCapture,
            "QA capture check failed: quit-after-capture flag did not parse.");

        FireChampionQaPerformanceConfig performance = FireChampionQaPerformance.Parse(new[]
        {
            FireChampionQaPerformance.ReportArgumentName,
            "perf.txt",
            FireChampionQaPerformance.DurationArgumentName,
            "12.5",
            FireChampionQaPerformance.WarmupArgumentName,
            "3.5",
            FireChampionQaPerformance.QuitAfterReportArgumentName
        });
        Require(errors,
            performance.IsRequested && performance.outputPath.EndsWith("perf.txt", StringComparison.OrdinalIgnoreCase),
            "QA performance check failed: report path argument did not parse.");
        Require(errors,
            Mathf.Abs(performance.durationSeconds - 12.5f) < 0.001f,
            "QA performance check failed: duration argument did not parse.");
        Require(errors,
            Mathf.Abs(performance.warmupSeconds - 3.5f) < 0.001f,
            "QA performance check failed: warmup argument did not parse.");
        Require(errors,
            performance.quitAfterReport,
            "QA performance check failed: exit-after-perf flag did not parse.");

        FireChampionSettingsSaveReloadQaConfig settingsSave = FireChampionSettingsSaveReloadQa.Parse(new[] { FireChampionSettingsSaveReloadQa.ReportArgumentName, "settings-save.txt", FireChampionSettingsSaveReloadQa.QuitAfterReportArgumentName });
        Require(errors,
            settingsSave.IsRequested && settingsSave.reportPath.EndsWith("settings-save.txt", StringComparison.OrdinalIgnoreCase),
            "QA settings save/reload check failed: report path argument did not parse.");
        Require(errors,
            settingsSave.quitAfterReport,
            "QA settings save/reload check failed: exit-after-settings-save flag did not parse.");

        FireChampionAutoMatchStabilityQaConfig stability = FireChampionAutoMatchStabilityQa.Parse(new[] { FireChampionAutoMatchStabilityQa.ReportArgumentName, "stability.txt", FireChampionAutoMatchStabilityQa.DurationArgumentName, "42.5", FireChampionAutoMatchStabilityQa.QuitAfterReportArgumentName });
        Require(errors,
            stability.IsRequested && stability.reportPath.EndsWith("stability.txt", StringComparison.OrdinalIgnoreCase),
            "QA stability check failed: report path argument did not parse.");
        Require(errors,
            Mathf.Abs(stability.durationSeconds - 42.5f) < 0.001f,
            "QA stability check failed: duration argument did not parse.");
        Require(errors,
            stability.quitAfterReport,
            "QA stability check failed: exit-after-stability flag did not parse.");
    }

    private static void ValidatePerformanceMetrics(List<string> errors)
    {
        FireChampionFrameTimeMetrics distribution = new FireChampionFrameTimeMetrics();
        for (int i = 0; i < 80; i++) distribution.Observe(0.010f, true);
        for (int i = 0; i < 15; i++) distribution.Observe(0.020f, true);
        for (int i = 0; i < 5; i++) distribution.Observe(0.050f, true);

        Require(errors, distribution.FrameCount == 100, "Performance metrics check failed: expected 100 valid samples.");
        Require(errors, distribution.LongFrameCount == 5, "Performance metrics check failed: expected five long frames.");
        Require(errors, distribution.SevereFrameCount == 0, "Performance metrics check failed: expected zero severe frames.");
        Require(errors, Math.Abs(distribution.Percentile(0.50) - 10.0) <= 0.26, "Performance metrics check failed: P50 should be near 10 ms.");
        Require(errors, Math.Abs(distribution.Percentile(0.95) - 20.0) <= 0.26, "Performance metrics check failed: P95 should be near 20 ms.");
        Require(errors, Math.Abs(distribution.Percentile(0.99) - 50.0) <= 0.26, "Performance metrics check failed: P99 should be near 50 ms.");

        FireChampionFrameTimeMetrics healthy = new FireChampionFrameTimeMetrics();
        FireChampionFrameTimeMetrics unfocused = new FireChampionFrameTimeMetrics();
        for (int i = 0; i < 60; i++)
        {
            healthy.Observe(0.016f, true);
            unfocused.Observe(0.016f, false);
        }

        FireChampionQaPerformanceResult eligibleResult = CreatePerformanceResultForValidation(healthy);
        eligibleResult.FinalizeAssessment();
        Require(errors, eligibleResult.passed, "Performance metrics check failed: healthy focused sample should pass.");
        Require(errors, eligibleResult.BuildReport().Contains("p95FrameMs=16"), "Performance metrics check failed: report should include P95.");

        FireChampionQaPerformanceResult ineligibleResult = CreatePerformanceResultForValidation(unfocused);
        ineligibleResult.FinalizeAssessment();
        Require(errors, !ineligibleResult.passed && !ineligibleResult.sampleEligible, "Performance metrics check failed: unfocused sample should be ineligible.");
        Require(errors, ineligibleResult.BuildReport().Contains("sampleEligible=false"), "Performance metrics check failed: report should expose sample eligibility.");
        Debug.Log("Fire Champion performance metrics validation passed.");
    }

    private static FireChampionQaPerformanceResult CreatePerformanceResultForValidation(FireChampionFrameTimeMetrics metrics)
    {
        return new FireChampionQaPerformanceResult
        {
            warmupSeconds = 2.0,
            targetDurationSeconds = 1.0,
            measuredDurationSeconds = 1.0,
            metrics = metrics,
            screenWidth = 1280,
            screenHeight = 720,
            targetFrameRate = 60,
            vSyncCount = 1,
            graphicsDevice = "Direct3D11",
            fullScreenMode = "Windowed",
            unityVersion = Application.unityVersion,
            platform = "WindowsPlayer"
        };
    }

    private static void ValidateNetworkMatchSync(List<string> errors)
    {
        FireChampionNetworkMatchSync sync = new FireChampionNetworkMatchSync();
        GameSnapshot active = new GameSnapshot { matchOver = false, hasMatchState = true, matchWinner = -1 };
        FireChampionNetworkMatchTransition transition = sync.Observe(active);
        Require(errors, transition.activeMatch && !transition.terminalMatch, "Network match sync check failed: active snapshot should mark an active match.");

        GameSnapshot clientWin = new GameSnapshot
        {
            matchOver = true,
            hasMatchState = true,
            matchWinner = 1,
            leftScore = 4,
            rightScore = 7,
            rallyHits = 8,
            longestRally = 12,
            smashes = 3,
            smashWinners = 2,
            errors = 4,
            skillsUsed = 5,
            serveFaults = 1
        };
        transition = sync.Observe(clientWin);
        Require(errors,
            transition.terminalMatch && transition.localPlayerWon && transition.shouldRecordCompletion && transition.winner == Side.Right,
            "Network match sync check failed: right-side terminal snapshot should be a recordable local victory.");
        transition = sync.Observe(clientWin);
        Require(errors, !transition.shouldRecordCompletion, "Network match sync check failed: duplicate terminal snapshot should not record twice.");
        Require(errors, FireChampionNetworkMatchSync.LocalSummaryTitle(true).Contains("胜利"), "Network match sync check failed: client victory title is incorrect.");
        Require(errors, FireChampionNetworkMatchSync.LocalSummaryTitle(false).Contains("惜败"), "Network match sync check failed: client loss title is incorrect.");

        transition = sync.Observe(active);
        Require(errors, transition.activeMatch, "Network match sync check failed: host rematch snapshot should reactivate the client.");
        GameSnapshot clientLoss = new GameSnapshot { matchOver = true, hasMatchState = true, matchWinner = 0, leftScore = 7, rightScore = 5 };
        transition = sync.Observe(clientLoss);
        Require(errors,
            transition.shouldRecordCompletion && !transition.localPlayerWon && transition.winner == Side.Left,
            "Network match sync check failed: a new rematch terminal snapshot should record a local loss once.");

        MatchStats decodedStats = clientWin.CreateMatchStats();
        Require(errors,
            decodedStats.rallyHits == 8
                && decodedStats.longestRally == 12
                && decodedStats.smashes == 3
                && decodedStats.smashWinners == 2
                && decodedStats.errors == 4
                && decodedStats.skillsUsed == 5
                && decodedStats.serveFaults == 1,
            "Network match sync check failed: snapshot stats were not reconstructed.");

        string encoded = clientWin.Encode();
        GameSnapshot decoded;
        Require(errors, GameSnapshot.TryDecode(encoded, out decoded) && decoded.hasMatchState && decoded.WinnerSide() == Side.Right, "Network match sync check failed: extended snapshot round trip failed.");
        string[] encodedParts = encoded.Split('|');
        string legacyPacket = string.Join("|", encodedParts, 0, 34);
        GameSnapshot legacyDecoded;
        Require(errors,
            GameSnapshot.TryDecode(legacyPacket, out legacyDecoded) && legacyDecoded.hasMetadata && !legacyDecoded.hasMatchState,
            "Network match sync check failed: legacy 34-field snapshot should remain decodable.");

        Require(errors,
            FireChampionCourtCollision.CrossedNetTooLow(new Vector2(-0.05f, 1.30f), new Vector2(0.05f, 1.00f), 1.25f),
            "Court collision check failed: crossing from inside net width should still hit the net.");
        Require(errors,
            !FireChampionCourtCollision.CrossedNetTooLow(new Vector2(-0.05f, 1.50f), new Vector2(0.05f, 1.40f), 1.25f),
            "Court collision check failed: a high crossing should clear the net.");
        Require(errors,
            !FireChampionCourtCollision.CrossedNetTooLow(new Vector2(-0.50f, 1.00f), new Vector2(-0.10f, 0.80f), 1.25f),
            "Court collision check failed: same-side motion should not hit the net.");
        Debug.Log("Fire Champion network match sync validation passed.");
    }

    private static void ValidateAssets(List<string> errors)
    {
        Require(errors, AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath) != null, "Missing startup scene: " + ScenePath);
        Require(errors, AssetDatabase.LoadAssetAtPath<TextAsset>(BalanceAssetPath) != null, "Missing balance data: " + BalanceAssetPath);
        Require(errors, AssetDatabase.LoadAssetAtPath<TextAsset>(AssetSourcesPath) != null, "Missing asset source manifest: " + AssetSourcesPath);

        for (int i = 0; i < RequiredUiResources.Length; i++)
        {
            Texture2D texture = Resources.Load<Texture2D>(RequiredUiResources[i]);
            Require(errors, texture != null, "Missing UI resource: Resources/" + RequiredUiResources[i]);
        }

        for (int i = 0; i < FireChampionVfxAssets.RequiredResourcePaths.Length; i++)
        {
            string path = FireChampionVfxAssets.RequiredResourcePaths[i];
            Texture2D texture = Resources.Load<Texture2D>(path);
            Require(errors, texture != null, "Missing VFX resource: Resources/" + path);
            if (texture != null)
            {
                Require(errors, texture.width == 256 && texture.height == 256, "VFX resource should be 256x256: Resources/" + path);
            }
        }

        for (int i = 0; i < FireChampionCourtAssets.RequiredResourcePaths.Length; i++)
        {
            string path = FireChampionCourtAssets.RequiredResourcePaths[i];
            Texture2D texture = Resources.Load<Texture2D>(path);
            Require(errors, texture != null, "Missing court background resource: Resources/" + path);
            if (texture != null)
            {
                Require(errors,
                    texture.width == FireChampionCourtAssets.BackgroundWidth && texture.height == FireChampionCourtAssets.BackgroundHeight,
                    "Court background resource should be 1280x720: Resources/" + path);
            }
        }

        FireChampionCourtAssets courtAssets = FireChampionCourtAssets.Load();
        Require(errors, courtAssets.Background(-1) != null, "Court background fallback should recover from a negative index.");
        Require(errors, courtAssets.Background(int.MaxValue) != null, "Court background fallback should recover from an oversized index.");

        for (int i = 0; i < FireChampionCharacterAssets.RequiredResourcePaths.Length; i++)
        {
            string path = FireChampionCharacterAssets.RequiredResourcePaths[i];
            Texture2D texture = Resources.Load<Texture2D>(path);
            Require(errors, texture != null, "Missing character cutout resource: Resources/" + path);
            if (texture != null)
            {
                Require(errors,
                    texture.width == FireChampionCharacterAssets.CutoutWidth && texture.height == FireChampionCharacterAssets.CutoutHeight,
                    "Character cutout resource should be 512x512: Resources/" + path);
            }
        }

        for (int i = 0; i < FireChampionAudioAssets.RequiredResourcePaths.Length; i++)
        {
            string path = FireChampionAudioAssets.RequiredResourcePaths[i];
            AudioClip clip = Resources.Load<AudioClip>(path);
            Require(errors, clip != null, "Missing audio resource: Resources/" + path);
            if (clip != null)
            {
                Require(errors, clip.samples > 0 && clip.length >= 0.03f, "Audio resource should be a non-empty short cue: Resources/" + path);
            }
        }
    }

    private static void ValidateLayout(List<string> errors)
    {
        FireChampionLayoutAuditReport report = FireChampionLayout.AuditCommonResolutions();
        Require(errors, report.failures == 0, "Layout audit failed: " + report.Summary());
        Require(errors, report.resolutionCount >= 5, "Layout audit failed: not enough screen sizes checked.");
        Require(errors, report.infoHiddenCount == 1, "Layout audit failed: expected only the narrow layout to hide the info card. " + report.Summary());
        Debug.Log("Fire Champion layout audit passed: " + report.Summary());
    }

    private static void ValidateBalance(List<string> errors)
    {
        FireChampionBalanceLoadReport loadReport = FireChampionBalanceConfig.LoadWithReport(false);
        Require(errors, loadReport.resourceFound, "Balance config resource was not found: Resources/" + FireChampionBalanceConfig.ResourcePath);
        Require(errors, loadReport.textLength > 0, "Balance config resource is empty: Resources/" + FireChampionBalanceConfig.ResourcePath);
        Require(errors, loadReport.IsValidResourceLoad, "Balance config must load from JSON without falling back to defaults. " + loadReport.message);
        Debug.Log("Fire Champion balance data loaded: " + loadReport.message);
        FireChampionBalanceConfig balance = loadReport.config;
        if (balance == null)
        {
            return;
        }

        CharacterConfig[] roster = balance.CreateCharacterRoster();
        CourtConfig[] courts = balance.CreateCourtConfigs();
        CosmeticConfig[] cosmetics = balance.CreateCosmetics();
        Require(errors, roster != null && roster.Length >= 4, "Expected at least four character configs.");
        Require(errors, courts != null && courts.Length >= 3, "Expected at least three court configs.");
        Require(errors, cosmetics != null && cosmetics.Length >= 1, "Expected at least one cosmetic config.");

        if (roster != null)
        {
            for (int i = 0; i < roster.Length; i++)
            {
                CharacterConfig character = roster[i];
                Require(errors, character != null, "Character config " + i + " is null.");
                if (character == null)
                {
                    continue;
                }

                Require(errors, !string.IsNullOrEmpty(character.code), "Character " + i + " has no code.");
                Require(errors, !string.IsNullOrEmpty(character.displayName), "Character " + character.code + " has no display name.");
                Require(errors, !string.IsNullOrEmpty(character.role), "Character " + character.code + " has no role.");
                Require(errors, !string.IsNullOrEmpty(character.descriptionText), "Character " + character.code + " has no description.");
                Require(errors, !string.IsNullOrEmpty(character.playStyleText), "Character " + character.code + " has no play-style text.");
                Require(errors, !string.IsNullOrEmpty(character.differenceText), "Character " + character.code + " has no difference text.");
                Require(errors, !string.IsNullOrEmpty(character.abilityBreakdownText), "Character " + character.code + " has no ability breakdown text.");
                Require(errors, !string.IsNullOrEmpty(character.passiveText), "Character " + character.code + " has no passive text.");
                Require(errors, !string.IsNullOrEmpty(character.skillText), "Character " + character.code + " has no skill text.");
                Require(errors, !string.IsNullOrEmpty(character.ultimateText), "Character " + character.code + " has no ultimate text.");
                Require(errors, !string.IsNullOrEmpty(character.strengthsText), "Character " + character.code + " has no strengths text.");
                Require(errors, !string.IsNullOrEmpty(character.weaknessText), "Character " + character.code + " has no weakness text.");
                Require(errors, !string.IsNullOrEmpty(character.recommendedText), "Character " + character.code + " has no recommended-player text.");
                Require(errors, !string.IsNullOrEmpty(character.statText), "Character " + character.code + " has no stat summary text.");
                Require(errors, character.moveSpeed > 0, "Character " + character.code + " has non-positive move speed.");
                Require(errors, character.jumpForce > 0, "Character " + character.code + " has non-positive jump force.");
                Require(errors, character.hitRadius > 0, "Character " + character.code + " has non-positive hit radius.");
                Require(errors, character.visualBodyScale > 0, "Character " + character.code + " has non-positive visual body scale.");
                Require(errors, character.visualLimbScale > 0, "Character " + character.code + " has non-positive visual limb scale.");
                Require(errors, character.visualHeadScale > 0, "Character " + character.code + " has non-positive visual head scale.");
                Require(errors, character.jerseyWhiteMix >= 0.0f && character.jerseyWhiteMix <= 1.0f, "Character " + character.code + " jersey mix must be 0..1.");
            }

            ValidateCharacterRoleDifferences(errors, roster);
        }

        if (courts != null)
        {
            for (int i = 0; i < courts.Length; i++)
            {
                CourtConfig court = courts[i];
                Require(errors, court != null, "Court config " + i + " is null.");
                if (court != null)
                {
                    Require(errors, !string.IsNullOrEmpty(court.name), "Court " + i + " has no name.");
                    Require(errors, court.period > 0, "Court " + court.name + " has non-positive wind period.");
                }
            }
        }

        ValidateRuleset(errors, balance.rules.standard, "standard");
        ValidateRuleset(errors, balance.rules.tournament, "tournament");
        ValidateRuleset(errors, balance.rules.practice, "practice");
        ValidateRuleset(errors, balance.rules.tutorial, "tutorial");
        ValidateCosmetics(errors, cosmetics);
        ValidateAiTuning(errors, balance.ai);
        Require(errors, balance.network.pingIntervalSeconds > 0.0f, "Network ping interval must be positive.");
        Require(errors, balance.network.pingRetrySeconds > balance.network.pingIntervalSeconds, "Network ping retry should be longer than the ping interval.");
        Require(errors, balance.gameplay.energy.maxEnergy > 0, "Max energy must be positive.");
        Require(errors, balance.gameplay.energy.skillCost > 0, "Skill cost must be positive.");
        Require(errors, balance.gameplay.practice.timelineCapacity >= 3 && balance.gameplay.practice.timelineCapacity <= 12, "Practice timeline capacity should be between 3 and 12.");
        Require(errors, balance.gameplay.swing.hitActiveWindow > 0, "Hit active window must be positive.");
        Require(errors, balance.gameplay.shot.smashPower > balance.gameplay.shot.flatSpeed, "Smash power should exceed flat shot speed.");
        Require(errors, balance.gameplay.shot.dropForward > 0, "Drop forward speed must be positive.");
        ValidateAudioCue(errors, balance.gameplay.audio.serve, "serve");
        ValidateAudioCue(errors, balance.gameplay.audio.normalHit, "normalHit");
        ValidateAudioCue(errors, balance.gameplay.audio.smashHit, "smashHit");
        ValidateAudioCue(errors, balance.gameplay.audio.scoreLeft, "scoreLeft");
        ValidateAudioCue(errors, balance.gameplay.audio.scoreRight, "scoreRight");
        Require(errors, balance.gameplay.audio.smashHit.frequency > balance.gameplay.audio.normalHit.frequency, "Audio check failed: smash hit cue should be brighter than normal hit.");
        ValidateFeedback(errors, balance.gameplay.feedback);
        ValidateVisuals(errors, balance.gameplay.visuals, balance.gameplay.swing);
    }

    private static void ValidateAiTuning(List<string> errors, BalanceAi ai)
    {
        Require(errors, ai != null, "AI tuning is missing.");
        if (ai == null)
        {
            return;
        }

        Require(errors, IsAlpha(ai.pressureSmashChanceBonus), "AI tuning check failed: pressure smash bonus must be 0..1.");
        Require(errors, ai.tacticalDropOpponentBackX > ai.tacticalLiftOpponentFrontX, "AI tuning check failed: drop should target deeper opponents than lift.");
        Require(errors, ai.tacticalDropMaxY > 0.0f, "AI tuning check failed: tactical drop max height must be positive.");
        Require(errors, IsAlpha(ai.tacticalDropChanceEasy) && IsAlpha(ai.tacticalDropChanceHard), "AI tuning check failed: tactical drop chance must be 0..1.");
        Require(errors, ai.tacticalDropChanceHard >= ai.tacticalDropChanceEasy, "AI tuning check failed: hard tactical drop chance should be >= easy.");
        Require(errors, IsAlpha(ai.tacticalLiftChanceEasy) && IsAlpha(ai.tacticalLiftChanceHard), "AI tuning check failed: tactical lift chance must be 0..1.");
        Require(errors, ai.tacticalLiftChanceHard >= ai.tacticalLiftChanceEasy, "AI tuning check failed: hard tactical lift chance should be >= easy.");
        Require(errors, ai.habitRecentWindowSamples >= ai.habitMinimumSamples && ai.habitRecentWindowSamples <= FireChampionShotHabitMemory.MaximumWindowSamples, "AI tuning check failed: recent habit window must contain the minimum reliable sample count and respect the storage cap.");
        Require(errors, ai.skillThreatDistance > 0.0f && ai.skillRepositionDistance > 0.0f, "AI tuning check failed: skill threat-window distances must be positive.");
        Require(errors, ai.roleStyles != null && ai.roleStyles.Length >= 4, "AI tuning check failed: all four role styles must be authored in balance data.");
        if (ai.roleStyles != null)
        {
            for (int i = 0; i < ai.roleStyles.Length; i++)
            {
                BalanceAiRoleStyle style = ai.roleStyles[i];
                Require(errors, style != null && !string.IsNullOrWhiteSpace(style.code), "AI tuning check failed: role style code is missing at index " + i + ".");
                if (style != null)
                {
                    Require(errors, style.dropChanceMultiplier > 0.0f && style.liftChanceMultiplier > 0.0f && style.smashChanceMultiplier > 0.0f, "AI tuning check failed: shot multipliers must be positive for " + style.code + ".");
                    Require(errors, style.skillNearMultiplier > 0.0f && style.skillRepositionMultiplier > 0.0f, "AI tuning check failed: skill-window multipliers must be positive for " + style.code + ".");
                }
            }
        }
    }

    private static void ValidateCharacterRoleDifferences(List<string> errors, CharacterConfig[] roster)
    {
        CharacterConfig core = FindCharacter(roster, "CORE");
        CharacterConfig dash = FindCharacter(roster, "DASH");
        CharacterConfig heavy = FindCharacter(roster, "HEAVY");
        CharacterConfig trick = FindCharacter(roster, "TRICK");
        Require(errors, core != null && dash != null && heavy != null && trick != null, "Expected CORE, DASH, HEAVY, and TRICK character codes.");
        if (core == null || dash == null || heavy == null || trick == null)
        {
            return;
        }

        Require(errors, core.hitRadius > dash.hitRadius && core.hitRadius > heavy.hitRadius && core.hitRadius > trick.hitRadius, "Role difference check failed: CORE should have the largest sweet spot.");
        Require(errors, dash.moveSpeed > core.moveSpeed && dash.moveSpeed > heavy.moveSpeed && dash.moveSpeed > trick.moveSpeed, "Role difference check failed: DASH should be the fastest.");
        Require(errors, heavy.smashBonus > core.smashBonus && heavy.smashBonus > dash.smashBonus && heavy.smashBonus > trick.smashBonus, "Role difference check failed: HEAVY should have the strongest smash.");
        Require(errors, heavy.moveSpeed < core.moveSpeed && heavy.moveSpeed < dash.moveSpeed && heavy.moveSpeed < trick.moveSpeed, "Role difference check failed: HEAVY should be the slowest.");
        Require(errors, trick.controlBonus > core.controlBonus && trick.controlBonus > dash.controlBonus && trick.controlBonus > heavy.controlBonus, "Role difference check failed: TRICK should have the strongest control.");
        Require(errors, trick.jumpForce > core.jumpForce && trick.jumpForce > dash.jumpForce && trick.jumpForce > heavy.jumpForce, "Role difference check failed: TRICK should jump the highest.");
        Require(errors, dash.visualBodyScale < core.visualBodyScale, "Role visual check failed: DASH should have a lighter silhouette than CORE.");
        Require(errors, heavy.visualBodyScale > core.visualBodyScale, "Role visual check failed: HEAVY should have the largest silhouette.");
        Require(errors, heavy.visualLimbScale > dash.visualLimbScale, "Role visual check failed: HEAVY limbs should read heavier than DASH.");
        Require(errors, trick.visualLimbScale <= core.visualLimbScale, "Role visual check failed: TRICK should keep a nimble silhouette.");
    }

    private static CharacterConfig FindCharacter(CharacterConfig[] roster, string code)
    {
        if (roster == null)
        {
            return null;
        }

        for (int i = 0; i < roster.Length; i++)
        {
            if (roster[i] != null && string.Equals(roster[i].code, code, StringComparison.OrdinalIgnoreCase))
            {
                return roster[i];
            }
        }

        return null;
    }

    private static void ValidateAudioCue(List<string> errors, BalanceToneCue cue, string label)
    {
        Require(errors, cue != null, "Missing audio cue: " + label);
        if (cue == null)
        {
            return;
        }

        Require(errors, cue.frequency > 0.0f, "Audio cue " + label + " frequency must be positive.");
        Require(errors, cue.duration > 0.0f, "Audio cue " + label + " duration must be positive.");
        Require(errors, cue.volumeMultiplier >= 0.0f, "Audio cue " + label + " volume multiplier must be non-negative.");
    }

    private static void ValidateFeedback(List<string> errors, BalanceFeedbackTuning feedback)
    {
        Require(errors, feedback != null, "Missing gameplay feedback tuning.");
        if (feedback == null)
        {
            return;
        }

        Require(errors, feedback.bannerDuration > 0.0f, "Feedback check failed: banner duration must be positive.");
        Require(errors, feedback.screenShakeFadeDuration > 0.0f, "Feedback check failed: screen shake fade duration must be positive.");
        Require(errors, feedback.hitShakeDuration > 0.0f, "Feedback check failed: hit shake duration must be positive.");
        Require(errors, feedback.scoreShakeDuration > 0.0f, "Feedback check failed: score shake duration must be positive.");
        Require(errors, feedback.hitShakeMagnitude >= 0.0f, "Feedback check failed: hit shake magnitude must be non-negative.");
        Require(errors, feedback.scoreShakeMagnitude >= 0.0f, "Feedback check failed: score shake magnitude must be non-negative.");
        Require(errors, feedback.smashScoreShakeMagnitude >= feedback.scoreShakeMagnitude, "Feedback check failed: smash-score shake should be at least normal score shake.");
        Require(errors, feedback.hitVfxDuration > 0.0f, "Feedback check failed: hit VFX duration must be positive.");
        Require(errors, feedback.scoreVfxDuration >= feedback.hitVfxDuration, "Feedback check failed: score VFX should last at least as long as hit VFX.");
        Require(errors, feedback.skillVfxDuration > 0.0f, "Feedback check failed: skill VFX duration must be positive.");
        Require(errors, feedback.hitVfxRadius > 0.0f, "Feedback check failed: hit VFX radius must be positive.");
        Require(errors, feedback.smashVfxRadius >= feedback.hitVfxRadius, "Feedback check failed: smash VFX radius should be at least hit radius.");
        Require(errors, feedback.scoreVfxRadius > 0.0f, "Feedback check failed: score VFX radius must be positive.");
        Require(errors, feedback.skillVfxRadius > 0.0f, "Feedback check failed: skill VFX radius must be positive.");
        Require(errors, feedback.maxVfxEvents >= 4 && feedback.maxVfxEvents <= 128, "Feedback check failed: VFX event cap should stay within 4..128.");
    }

    private static void ValidateVisuals(
        List<string> errors,
        BalanceVisualTuning visuals,
        BalanceSwingTuning swing)
    {
        Require(errors, visuals != null, "Missing gameplay visual tuning.");
        if (visuals == null)
        {
            return;
        }

        Require(errors, visuals.courtSurfaceTopY > 0.0f, "Visual check failed: court surface top must be positive.");
        Require(errors, visuals.courtStripeCount >= 1, "Visual check failed: court stripe count must be at least one.");
        Require(errors, visuals.bodyWidth > 0.0f, "Visual check failed: body width must be positive.");
        Require(errors, visuals.limbWidth > 0.0f, "Visual check failed: limb width must be positive.");
        Require(errors, visuals.headRadius > 0.0f, "Visual check failed: head radius must be positive.");
        Require(errors, visuals.playerShadowWidth > 0.0f && visuals.playerShadowHeight > 0.0f, "Visual check failed: player shadow dimensions must be positive.");
        Require(errors, IsAlpha(visuals.playerShadowAlpha), "Visual check failed: player shadow alpha must be 0..1.");
        Require(errors, visuals.shadowMinScale > 0.0f && visuals.shadowMinScale <= 1.0f, "Visual check failed: minimum shadow scale must be within 0..1.");
        Require(errors, visuals.shadowFullHeight > 0.0f, "Visual check failed: shadow full-height distance must be positive.");
        Require(errors, IsAlpha(visuals.shadowAirAlphaMultiplier), "Visual check failed: airborne shadow alpha multiplier must be 0..1.");
        Require(errors, visuals.idleBobPixels > 0.0f && visuals.idleBobFrequency > 0.0f, "Visual check failed: idle motion tuning must be positive.");
        Require(errors, visuals.airborneScaleX > 0.0f && visuals.airborneScaleY > 0.0f, "Visual check failed: airborne scale must be positive.");
        Require(errors, visuals.airborneTiltDegrees > 0.0f && visuals.airborneFullTiltVelocity > 0.0f, "Visual check failed: airborne tilt tuning must be positive.");
        Require(errors, visuals.swingLeanDegrees > 0.0f && visuals.swingForwardPixels > 0.0f, "Visual check failed: swing motion tuning must be positive.");
        Require(errors, visuals.swingScaleX > 0.0f && visuals.swingScaleY > 0.0f, "Visual check failed: swing scale must be positive.");
        Require(errors, visuals.skillPulseScale > 0.0f && visuals.skillPulseFrequency > 0.0f, "Visual check failed: skill pulse tuning must be positive.");
        Require(errors, visuals.skillAuraWidth > 0.0f && visuals.skillAuraHeight > 0.0f, "Visual check failed: skill aura dimensions must be positive.");
        Require(errors, visuals.racketOuterRadiusX > visuals.racketInnerRadiusX, "Visual check failed: racket outer width should exceed inner width.");
        Require(errors, visuals.racketOuterRadiusY > visuals.racketInnerRadiusY, "Visual check failed: racket outer height should exceed inner height.");
        Require(errors, visuals.swingArcBaseRadius > 0.0f && visuals.swingArcTimerScale > 0.0f, "Visual check failed: swing arc tuning must be positive.");
        Require(errors, IsAlpha(visuals.courtTopHighlightAlpha), "Visual check failed: court top highlight alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.courtStripeAlpha), "Visual check failed: court stripe alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.courtAlternateStripeAlpha), "Visual check failed: court alternate stripe alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.courtLineShadowAlpha), "Visual check failed: court line shadow alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.courtSoftLineAlpha), "Visual check failed: court soft line alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.courtGlowAlpha), "Visual check failed: court glow alpha must be 0..1.");
        Require(errors, IsAlpha(visuals.skillAuraAlpha), "Visual check failed: skill aura alpha must be 0..1.");

        PlayerActor idle = new PlayerActor(Side.Left, 0, -4.0f);
        FireChampionCharacterMotionPose idlePose = FireChampionCharacterMotion.Evaluate(idle, 0.5f, 0.0f, visuals, swing);
        PlayerActor airborne = new PlayerActor(Side.Left, 0, -4.0f)
        {
            y = 1.2f,
            vy = 5.0f,
            grounded = false
        };
        FireChampionCharacterMotionPose airbornePose = FireChampionCharacterMotion.Evaluate(airborne, 0.5f, 0.0f, visuals, swing);
        PlayerActor swinging = new PlayerActor(Side.Right, 0, 4.0f)
        {
            swingTimer = swing == null ? 0.2f : swing.swingPoseTimer
        };
        FireChampionCharacterMotionPose swingPose = FireChampionCharacterMotion.Evaluate(swinging, 0.5f, 0.0f, visuals, swing);
        Require(errors, idlePose.IsFinite && airbornePose.IsFinite && swingPose.IsFinite, "Character motion check failed: pose contains non-finite values.");
        Require(errors, airbornePose.scale.y > airbornePose.scale.x, "Character motion check failed: airborne pose should stretch vertically.");
        Require(errors, airbornePose.shadowScale < idlePose.shadowScale && airbornePose.shadowAlpha < idlePose.shadowAlpha, "Character motion check failed: airborne shadow should shrink and fade.");
        Require(errors, swingPose.rotationDegrees > 0.0f && swingPose.offset.x < 0.0f, "Character motion check failed: right-facing swing pose should lean and travel toward its facing direction.");
        Vector2 pivot = new Vector2(320.0f, 480.0f);
        Matrix4x4 poseMatrix = FireChampionCharacterMotion.BuildGuiMatrix(Matrix4x4.identity, pivot, swingPose);
        Vector3 movedPivot = poseMatrix.MultiplyPoint3x4(new Vector3(pivot.x, pivot.y, 0.0f));
        Require(
            errors,
            !float.IsNaN(movedPivot.x) &&
            !float.IsNaN(movedPivot.y) &&
            !float.IsInfinity(movedPivot.x) &&
            !float.IsInfinity(movedPivot.y),
            "Character motion check failed: GUI pose matrix produced non-finite coordinates.");
        Require(
            errors,
            Vector2.Distance(new Vector2(movedPivot.x, movedPivot.y), pivot + swingPose.offset) < 0.01f,
            "Character motion check failed: GUI pose matrix did not preserve the foot pivot.");
        Debug.Log("Fire Champion character motion validation passed.");
    }

    private static void ValidateCosmetics(List<string> errors, CosmeticConfig[] cosmetics)
    {
        Require(errors, cosmetics != null && cosmetics.Length > 0, "Cosmetic check failed: catalog is empty.");
        if (cosmetics == null || cosmetics.Length == 0)
        {
            return;
        }

        HashSet<string> ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        bool hasDefault = false;
        for (int i = 0; i < cosmetics.Length; i++)
        {
            CosmeticConfig cosmetic = cosmetics[i];
            Require(errors, cosmetic != null, "Cosmetic check failed: entry " + i + " is null.");
            if (cosmetic == null)
            {
                continue;
            }

            Require(errors, !string.IsNullOrEmpty(cosmetic.id), "Cosmetic check failed: entry " + i + " has no id.");
            Require(errors, !string.IsNullOrEmpty(cosmetic.displayName), "Cosmetic check failed: " + cosmetic.id + " has no display name.");
            Require(errors, !string.IsNullOrEmpty(cosmetic.description), "Cosmetic check failed: " + cosmetic.id + " has no description.");
            Require(errors, !string.IsNullOrEmpty(cosmetic.unlockLabel), "Cosmetic check failed: " + cosmetic.id + " has no unlock label.");
            Require(errors, IsAlpha(cosmetic.tint.a), "Cosmetic check failed: " + cosmetic.id + " tint alpha must be 0..1.");
            Require(errors, cosmetic.tintBlend >= 0.0f && cosmetic.tintBlend <= 1.0f, "Cosmetic check failed: " + cosmetic.id + " tint blend must be 0..1.");
            if (!string.IsNullOrEmpty(cosmetic.id))
            {
                Require(errors, ids.Add(cosmetic.id), "Cosmetic check failed: duplicate id " + cosmetic.id + ".");
                if (string.Equals(cosmetic.id, "default", StringComparison.OrdinalIgnoreCase))
                {
                    hasDefault = true;
                    Require(errors, cosmetic.tintBlend <= 0.0f, "Cosmetic check failed: default cosmetic should not tint the role color.");
                }
            }
        }

        Require(errors, hasDefault, "Cosmetic check failed: catalog must include a default cosmetic.");
    }

    private static bool IsAlpha(float value)
    {
        return value >= 0.0f && value <= 1.0f;
    }

    private static void ValidateRuleset(List<string> errors, BalanceRuleset rules, string label)
    {
        Require(errors, rules != null, "Missing ruleset: " + label);
        if (rules == null)
        {
            return;
        }

        Require(errors, rules.pointsToWin > 0, label + " pointsToWin must be positive.");
        Require(errors, rules.winBy > 0, label + " winBy must be positive.");
        Require(errors, rules.hardCap >= rules.pointsToWin, label + " hardCap must be >= pointsToWin.");
        Require(errors, rules.bestOf > 0, label + " bestOf must be positive.");
        Require(errors, rules.bestOf % 2 == 1, label + " bestOf should be odd.");
    }

    private static void ValidateMatchRules(List<string> errors)
    {
        RulesetConfig rules = new RulesetConfig();
        Require(errors, FireChampionMatchRules.IsGameWon(rules, 7, 5), "Rule check failed: 7-5 should win.");
        Require(errors, !FireChampionMatchRules.IsGameWon(rules, 7, 6), "Rule check failed: 7-6 should not win before win-by-two.");
        Require(errors, FireChampionMatchRules.IsGameWon(rules, 11, 10), "Rule check failed: hard cap should win.");
        Require(errors, FireChampionMatchRules.GamesNeededToWinMatch(RulesetConfig.Tournament()) == 2, "Rule check failed: best-of-three should require two games.");
        Require(errors, FireChampionMatchRules.IsServeFault(0, Side.Right, Side.Left), "Rule check failed: zero-hit point against server should be serve fault.");
    }

    private static void ValidateProfileProgression(List<string> errors)
    {
        ProfileData profile = new ProfileData();
        profile.StartTournamentRun(3);
        Require(errors, profile.HasActiveTournamentRun(3), "Profile check failed: new tournament run should be active.");
        Require(errors, profile.CurrentTournamentRound(3) == 0, "Profile check failed: new tournament run should start at round 0.");

        int medals = profile.RecordTournamentMatchResult(0, true, false, 1, 3);
        Require(errors, medals == 1, "Profile check failed: non-final tournament win should grant medals.");
        Require(errors, profile.HasActiveTournamentRun(3), "Profile check failed: non-final tournament win should keep run active.");
        Require(errors, profile.CurrentTournamentRound(3) == 1, "Profile check failed: non-final tournament win should resume next round.");

        profile.RecordTournamentMatchResult(1, false, false, 2, 3);
        Require(errors, !profile.HasActiveTournamentRun(3), "Profile check failed: tournament loss should clear active run.");

        profile.StartTournamentRun(3);
        profile.SetTournamentResumeRound(2, 3);
        profile.RecordTournamentMatchResult(2, true, true, 5, 3);
        Require(errors, !profile.HasActiveTournamentRun(3), "Profile check failed: final tournament win should clear active run.");
    }

    private static void ValidateProfileRuntime(List<string> errors)
    {
        CharacterConfig[] roster = CharacterConfig.CreateDefaultRoster();
        CourtConfig[] courts = CourtConfig.CreateDefaultCourts();
        CosmeticConfig[] cosmetics = CosmeticConfig.CreateDefaultCosmetics();

        ProfileData profile = new ProfileData();
        profile.nickname = "   123456789012345678901234567890   ";
        profile.p1 = null;
        profile.p2 = null;
        profile.selectedLeftCharacter = -20;
        profile.selectedRightCharacter = 999;
        profile.selectedLeftCosmetic = 999;
        profile.selectedRightCosmetic = -4;
        profile.selectedCourt = 999;
        profile.tournamentRunActive = true;
        profile.tournamentResumeRound = 999;
        profile.aiHighSamples = 12;
        profile.aiFlatSamples = 3;
        profile.aiSmashSamples = 3;
        profile.aiHighRatio = 12.0f / 18.0f;
        profile.aiFlatRatio = 3.0f / 18.0f;
        profile.aiSmashRatio = 3.0f / 18.0f;

        profile = FireChampionProfileRuntime.NormalizeProfile(profile, roster, courts, cosmetics, TournamentProgression.RoundCount, 12);
        Require(errors, profile.p1 != null && profile.p2 != null, "Profile runtime check failed: default key bindings should be restored.");
        Require(errors, profile.nickname.Length == FireChampionProfileRuntime.MaxNicknameLength, "Profile runtime check failed: nickname should be trimmed and clamped.");
        Require(errors, profile.selectedLeftCharacter == 0, "Profile runtime check failed: low left character index should clamp to zero.");
        Require(errors, profile.selectedRightCharacter == roster.Length - 1, "Profile runtime check failed: high right character index should clamp to roster length.");
        Require(errors, profile.selectedLeftCosmetic == cosmetics.Length - 1, "Profile runtime check failed: high cosmetic index should clamp to catalog length.");
        Require(errors, profile.selectedRightCosmetic == 0, "Profile runtime check failed: low cosmetic index should clamp to zero.");
        Require(errors, profile.selectedCourt == courts.Length - 1, "Profile runtime check failed: high court index should clamp to court length.");
        Require(errors, profile.CurrentTournamentRound(TournamentProgression.RoundCount) == TournamentProgression.RoundCount - 1, "Profile runtime check failed: tournament resume round should normalize.");
        Require(errors, profile.TotalAiSamples() == 18, "Profile runtime check failed: legacy migration should preserve lifetime habit totals.");
        Require(errors, profile.RecentAiSamples() == 12, "Profile runtime check failed: legacy habit migration should fill the requested recent window.");
        Require(errors, Mathf.Abs(profile.aiHighRatio - 8.0f / 12.0f) < 0.001f && Mathf.Abs(profile.aiFlatRatio - 2.0f / 12.0f) < 0.001f && Mathf.Abs(profile.aiSmashRatio - 2.0f / 12.0f) < 0.001f, "Profile runtime check failed: legacy migration should preserve the 12/3/3 shot distribution in the recent window.");

        ProfileData changingStyle = new ProfileData();
        for (int i = 0; i < 12; i++) changingStyle.RecordHumanShot(true, ShotType.High, 12);
        for (int i = 0; i < 12; i++) changingStyle.RecordHumanShot(true, ShotType.Smash, 12);
        Require(errors, changingStyle.TotalAiSamples() == 24, "Profile runtime check failed: recent trimming should not delete lifetime habit totals.");
        Require(errors, changingStyle.RecentAiSamples() == 12 && Mathf.Abs(changingStyle.aiSmashRatio - 1.0f) < 0.001f && changingStyle.aiHighRatio < 0.001f, "Profile runtime check failed: latest full window should replace an older playstyle.");

        ProfileData dirtyHistory = new ProfileData { aiRecentShotHistory = "h?f!sSHx" };
        dirtyHistory.NormalizeAiMemory(4);
        Require(errors, dirtyHistory.aiRecentShotHistory == "FSSH" && dirtyHistory.RecentAiSamples() == 4, "Profile runtime check failed: recent history should uppercase, sanitize, and retain the latest valid samples.");
        dirtyHistory.ResetAiMemory();
        Require(errors, dirtyHistory.TotalAiSamples() == 0 && dirtyHistory.RecentAiSamples() == 0 && dirtyHistory.DominantShotBias() == 0.0f, "Profile runtime check failed: AI memory reset should clear lifetime and recent data together.");

        ProfileData fallbackProfile = FireChampionProfileRuntime.NormalizeProfile(null, null, null, null, 0);
        Require(errors, fallbackProfile != null && fallbackProfile.nickname == "Player", "Profile runtime check failed: null profile should normalize to Player.");
        Require(errors, FireChampionProfileRuntime.ClampNickname("  Ace  ") == "Ace", "Profile runtime check failed: nickname should trim whitespace.");

        PlayerActor actor = new PlayerActor(Side.Left, 0, -2.5f);
        profile.selectedLeftCosmetic = 0;
        Color defaultAccent = FireChampionProfileRuntime.ActorAccent(actor, roster, cosmetics, profile);
        Require(errors, Mathf.Approximately(defaultAccent.r, roster[0].accent.r) && Mathf.Approximately(defaultAccent.g, roster[0].accent.g), "Profile runtime check failed: default cosmetic should keep base accent.");

        profile.selectedLeftCosmetic = Mathf.Min(1, cosmetics.Length - 1);
        Color tintedAccent = FireChampionProfileRuntime.ActorAccent(actor, roster, cosmetics, profile);
        bool tintChanged = !Mathf.Approximately(tintedAccent.r, roster[0].accent.r) || !Mathf.Approximately(tintedAccent.g, roster[0].accent.g) || !Mathf.Approximately(tintedAccent.b, roster[0].accent.b);
        Require(errors, cosmetics.Length <= 1 || tintChanged, "Profile runtime check failed: non-default cosmetic should tint the actor accent.");
        Debug.Log("Fire Champion profile runtime validation passed.");
    }

    private static void ValidateProfilePersistence(List<string> errors)
    {
        string tempDirectory = Path.Combine(Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", "outputs")), "FireChampionProfileStoreValidator");
        try
        {
            if (Directory.Exists(tempDirectory))
            {
                Directory.Delete(tempDirectory, true);
            }

            ProfileData profile = CreateProfilePersistenceFixture();
            Require(errors, ProfileStore.SaveToDirectory(profile, tempDirectory), "Profile persistence check failed: save did not report success.");
            ProfileData loaded = ProfileStore.LoadFromDirectory(tempDirectory);
            Require(errors, ProfilePersistenceFixtureMatches(loaded), "Profile persistence check failed: loaded profile does not match saved fixture.");
            Require(errors, ProfileStore.LastOperationSucceeded, "Profile persistence check failed: ProfileStore should report the latest load/save as successful.");
            string profilePath = Path.Combine(tempDirectory, ProfileStore.FileName);
            string backupPath = profilePath + FireChampionAtomicFileStore.BackupSuffix;
            string temporaryPath = profilePath + FireChampionAtomicFileStore.TemporarySuffix;
            Require(errors, File.Exists(backupPath), "Profile persistence check failed: first save should create a recovery backup.");

            File.WriteAllText(temporaryPath, "stale temporary file");
            Require(errors, ProfileStore.SaveToDirectory(profile, tempDirectory), "Profile persistence check failed: save with stale temporary file did not succeed.");
            Require(errors, !File.Exists(temporaryPath), "Profile persistence check failed: stale temporary file should be cleaned during save.");

            File.WriteAllText(profilePath, "{}");
            ProfileData recovered = ProfileStore.LoadFromDirectory(tempDirectory);
            Require(errors, ProfilePersistenceFixtureMatches(recovered), "Profile persistence check failed: corrupt primary should recover the complete backup fixture.");
            Require(errors, ProfileStore.LastOperationSucceeded && ProfileStore.LastRecoveryUsed, "Profile persistence check failed: backup recovery should be reported as a successful recovery.");
            Require(errors, ProfileStore.LastPrimaryRepairSucceeded, "Profile persistence check failed: backup recovery should repair the primary file.");

            if (File.Exists(backupPath))
            {
                File.Delete(backupPath);
            }

            ProfileData repairedPrimary = ProfileStore.LoadFromDirectory(tempDirectory);
            Require(errors, ProfilePersistenceFixtureMatches(repairedPrimary), "Profile persistence check failed: repaired primary should load after the backup is removed.");
            Require(errors, ProfileStore.LastOperationSucceeded && !ProfileStore.LastRecoveryUsed, "Profile persistence check failed: repaired primary should load without backup recovery.");
            Require(errors, !ProfileStore.DataDirectory.ToLowerInvariant().Contains("locallow"), "Profile persistence check failed: normal data directory should not use LocalLow.");
            Debug.Log("Fire Champion atomic profile persistence and recovery validation passed: " + tempDirectory);
        }
        finally
        {
            if (Directory.Exists(tempDirectory))
            {
                Directory.Delete(tempDirectory, true);
            }
        }
    }

    private static void ValidateSettingsSaveReloadQa(List<string> errors)
    {
        string tempDirectory = Path.Combine(Path.GetFullPath(Path.Combine(Application.dataPath, "..", "..", "outputs")), "FireChampionSettingsSaveReloadValidator");
        FireChampionSettingsSaveReloadQaResult result = FireChampionSettingsSaveReloadQa.RunCheck(tempDirectory);
        string report = FireChampionSettingsSaveReloadQa.ReportText(result);
        Require(errors, result.Passed, "Settings save/reload QA check failed: isolated Player-style save/load did not pass. " + result.status);
        Require(errors, report.Contains("passed=true"), "Settings save/reload QA check failed: report should include passed=true.");
        Require(errors, report.Contains("recentHabitHistoryMatches=true"), "Settings save/reload QA check failed: report should confirm recent habit history persistence.");
        Require(errors, report.Contains("backupCreated=true"), "Settings save/reload QA check failed: report should confirm backup creation.");
        Require(errors, report.Contains("corruptionRecoverySucceeded=true"), "Settings save/reload QA check failed: report should confirm corrupt-primary recovery.");
        Require(errors, report.Contains("primaryRepairSucceeded=true"), "Settings save/reload QA check failed: report should confirm primary repair.");
        Require(errors, report.Contains("directoryOutsideLocalLow=true"), "Settings save/reload QA check failed: report should confirm non-LocalLow directory.");
        Require(errors, report.Contains("tempDirectoryCleaned=true"), "Settings save/reload QA check failed: report should confirm temporary directory cleanup.");
        Require(errors, !Directory.Exists(tempDirectory), "Settings save/reload QA check failed: temporary profile directory should be cleaned up.");
        Debug.Log("Fire Champion settings save/reload QA validation passed.");
    }

    private static void ValidateAutoMatchStabilityQa(List<string> errors)
    {
        FireChampionAutoMatchStabilitySample[] samples = new FireChampionAutoMatchStabilitySample[120];
        for (int i = 0; i < samples.Length; i++)
        {
            FireChampionAutoMatchStabilitySample sample = new FireChampionAutoMatchStabilitySample();
            sample.screen = i == samples.Length - 1 ? ScreenState.Summary : ScreenState.Playing;
            sample.mode = GameMode.QuickAi;
            sample.qaAutoPlay = true;
            sample.leftScore = i >= 35 ? 1 : 0;
            sample.rightScore = i >= 78 ? 1 : 0;
            sample.rallyHits = i % 7;
            sample.longestRally = Mathf.Min(9, i / 8);
            sample.errors = i / 30;
            sample.skillsUsed = i / 50;
            sample.waitingForServe = i % 19 < 2;
            sample.matchOver = i == samples.Length - 1;
            sample.shuttleX = Mathf.Sin(i * 0.15f) * 2.0f;
            sample.shuttleY = 1.0f + Mathf.Abs(Mathf.Cos(i * 0.13f));
            sample.shuttleVx = Mathf.Cos(i * 0.11f);
            sample.shuttleVy = Mathf.Sin(i * 0.17f);
            sample.leftX = -3.0f + Mathf.Sin(i * 0.08f);
            sample.leftY = 0.0f;
            sample.rightX = 3.0f + Mathf.Cos(i * 0.07f);
            sample.rightY = 0.0f;
            samples[i] = sample;
        }

        FireChampionAutoMatchStabilityQaResult result = FireChampionAutoMatchStabilityQa.AnalyzeSamples(6.0f, samples, 0.05f);
        string report = FireChampionAutoMatchStabilityQa.ReportText(result);
        Require(errors, result.Passed, "Auto-match stability QA check failed: healthy synthetic samples should pass. " + result.failure);
        Require(errors, report.Contains("passed=true"), "Auto-match stability QA check failed: report should include passed=true.");
        Require(errors, report.Contains("finiteState=true"), "Auto-match stability QA check failed: report should confirm finite state.");
        Require(errors, report.Contains("scoreEvents="), "Auto-match stability QA check failed: report should include score event count.");

        FireChampionAutoMatchStabilitySample badSample = samples[0];
        badSample.shuttleX = float.NaN;
        FireChampionAutoMatchStabilitySample[] badSamples = new FireChampionAutoMatchStabilitySample[samples.Length];
        for (int i = 0; i < badSamples.Length; i++)
        {
            badSamples[i] = i == 0 ? badSample : samples[i];
        }

        FireChampionAutoMatchStabilityQaResult badResult = FireChampionAutoMatchStabilityQa.AnalyzeSamples(6.0f, badSamples, 0.05f);
        Require(errors, !badResult.Passed && !badResult.finiteState, "Auto-match stability QA check failed: invalid physics sample should fail.");
        Debug.Log("Fire Champion auto-match stability QA validation passed.");
    }

    private static ProfileData CreateProfilePersistenceFixture()
    {
        ProfileData profile = new ProfileData();
        profile.nickname = "ValidatorProfile";
        profile.p1.left = KeyCode.J;
        profile.p1.right = KeyCode.L;
        profile.p1.up = KeyCode.I;
        profile.p1.down = KeyCode.K;
        profile.p1.swing = KeyCode.U;
        profile.p1.skill = KeyCode.O;
        profile.p2.left = KeyCode.Keypad4;
        profile.p2.right = KeyCode.Keypad6;
        profile.p2.up = KeyCode.Keypad8;
        profile.p2.down = KeyCode.Keypad5;
        profile.p2.swing = KeyCode.Keypad1;
        profile.p2.skill = KeyCode.Keypad2;
        profile.selectedLeftCharacter = 2;
        profile.selectedRightCharacter = 3;
        profile.selectedLeftCosmetic = 1;
        profile.selectedRightCosmetic = 2;
        profile.selectedCourt = 2;
        profile.totalWins = 7;
        profile.totalLosses = 3;
        profile.tournamentWins = 1;
        profile.tournamentRunsStarted = 4;
        profile.tournamentRoundsWon = 5;
        profile.tournamentBestRoundReached = 3;
        profile.tournamentFinalsReached = 2;
        profile.tournamentRunnerUps = 1;
        profile.tournamentMedals = 9;
        profile.badges = 6;
        profile.masterVolume = 0.42f;
        profile.screenShake = false;
        profile.highContrast = true;
        profile.RecordHumanShot(true, ShotType.High);
        profile.RecordHumanShot(true, ShotType.Smash);
        profile.RecordHumanShot(true, ShotType.Flat);
        profile.RecordHumanShot(true, ShotType.Flat);
        profile.SetTournamentResumeRound(1, TournamentProgression.RoundCount);
        profile.RecordPracticeSession(new PracticeSessionSummary
        {
            targetAttempts = 6,
            targetHits = 4,
            bestTargetStreak = 3,
            hitContacts = 8,
            sweetSpotHits = 2,
            solidHits = 4,
            edgeHits = 2,
            bestCleanStreak = 5
        });
        return profile;
    }

    private static bool ProfilePersistenceFixtureMatches(ProfileData loaded)
    {
        if (loaded == null || loaded.p1 == null || loaded.p2 == null)
        {
            return false;
        }

        return loaded.nickname == "ValidatorProfile"
            && loaded.p1.left == KeyCode.J
            && loaded.p1.right == KeyCode.L
            && loaded.p1.up == KeyCode.I
            && loaded.p1.down == KeyCode.K
            && loaded.p1.swing == KeyCode.U
            && loaded.p1.skill == KeyCode.O
            && loaded.p2.left == KeyCode.Keypad4
            && loaded.p2.right == KeyCode.Keypad6
            && loaded.p2.up == KeyCode.Keypad8
            && loaded.p2.down == KeyCode.Keypad5
            && loaded.p2.swing == KeyCode.Keypad1
            && loaded.p2.skill == KeyCode.Keypad2
            && loaded.selectedLeftCharacter == 2
            && loaded.selectedRightCharacter == 3
            && loaded.selectedLeftCosmetic == 1
            && loaded.selectedRightCosmetic == 2
            && loaded.selectedCourt == 2
            && loaded.totalWins == 7
            && loaded.totalLosses == 3
            && loaded.tournamentWins == 1
            && loaded.tournamentRunsStarted == 4
            && loaded.tournamentRoundsWon == 5
            && loaded.tournamentBestRoundReached == 3
            && loaded.tournamentFinalsReached == 2
            && loaded.tournamentRunnerUps == 1
            && loaded.tournamentMedals == 9
            && loaded.tournamentRunActive
            && loaded.tournamentResumeRound == 1
            && loaded.badges == 6
            && Mathf.Abs(loaded.masterVolume - 0.42f) < 0.001f
            && !loaded.screenShake
            && loaded.highContrast
            && loaded.aiHighSamples == 1
            && loaded.aiFlatSamples == 2
            && loaded.aiSmashSamples == 1
            && loaded.aiRecentShotHistory == "HSFF"
            && loaded.RecentAiSamples() == 4
            && Mathf.Abs(loaded.aiHighRatio - 0.25f) < 0.001f
            && Mathf.Abs(loaded.aiFlatRatio - 0.5f) < 0.001f
            && Mathf.Abs(loaded.aiSmashRatio - 0.25f) < 0.001f
            && loaded.practiceSessions == 1
            && loaded.practiceTargetAttempts == 6
            && loaded.practiceTargetHits == 4
            && loaded.practiceBestTargetStreak == 3
            && loaded.practiceHitContacts == 8
            && loaded.practiceSweetSpotHits == 2
            && loaded.practiceSolidHits == 4
            && loaded.practiceEdgeHits == 2
            && loaded.practiceBestCleanStreak == 5;
    }

    private static void ValidateAiController(List<string> errors)
    {
        FireChampionBalanceConfig balance = FireChampionBalanceConfig.CreateDefault();
        BalanceAi tuning = new BalanceAi();
        tuning.randomMistakeChanceEasy = 0.0f;
        tuning.randomMistakeChanceHard = 0.0f;
        tuning.movementDeadzoneEasy = 0.01f;
        tuning.movementDeadzoneHard = 0.01f;

        PlayerActor ai = new PlayerActor(Side.Right, 0, 3.0f);
        PlayerActor opponent = new PlayerActor(Side.Left, 0, -3.0f);
        ai.aiDifficulty = 1.0f;
        ai.aiThinkTimer = 0.0f;

        FireChampionAiContext context = new FireChampionAiContext();
        context.tuning = tuning;
        context.gameplay = balance.gameplay;
        context.rules = RulesetConfig.Standard();
        context.character = balance.CreateCharacterRoster()[0];
        context.profile = new ProfileData();
        context.shuttle = new ShuttleState
        {
            position = new Vector2(-3.0f, 1.0f),
            velocity = new Vector2(-1.0f, 0.0f),
            spin = 0.0f
        };
        context.racketPosition = new Vector2(ai.x, 1.2f);
        context.courtWind = Vector2.zero;
        context.gravity = -9.4f;
        context.shuttleDrag = 0.72f;
        context.courtSpeedMultiplier = 1.0f;
        context.courtHalfWidth = balance.gameplay.court.courtHalfWidth;
        context.bannerTimer = 1.0f;
        context.deltaTime = 0.016f;

        FireChampionAiDecision decision = FireChampionAiController.BuildInput(ai, opponent, context);
        Require(errors, decision.input.horizontal > 0, "AI check failed: right-side AI should move toward home target when not threatened.");
        Require(errors, ai.aiTargetX > ai.x, "AI check failed: home target should be to the right of the sampled AI position.");
        Require(errors, FireChampionAiController.ClampTargetX(tuning, Side.Right, 100.0f, 8.0f) <= 8.0f, "AI check failed: right clamp should stay inside court.");
        Require(errors, FireChampionAiController.ClampTargetX(tuning, Side.Left, -100.0f, 8.0f) >= -8.0f, "AI check failed: left clamp should stay inside court.");
        GameInput tacticalInput = new GameInput { horizontal = 1, vertical = 0, swingPressed = true, dropIntent = true };
        GameInput decodedInput = GameInput.Decode(tacticalInput.Encode());
        Require(errors, decodedInput.dropIntent, "Input check failed: tactical drop intent should round-trip through network encoding.");
        Require(errors, !GameInput.Decode("0,0,0,0,0,0").dropIntent, "Input check failed: legacy six-field network input should decode without drop intent.");

        Require(errors, tuning.habitMinimumSamples >= 9 && tuning.habitThreshold > 1.0f / 3.0f, "AI habit check failed: adaptation needs a reliable sample floor and meaningful dominance threshold.");
        Require(errors, tuning.habitRecentWindowSamples >= tuning.habitMinimumSamples, "AI habit check failed: recent window should hold at least the reliable sample floor.");
        ProfileData oneSample = new ProfileData();
        oneSample.RecordHumanShot(true, ShotType.High);
        ProfileData balancedHabits = new ProfileData();
        ProfileData dominantHabits = new ProfileData();
        for (int i = 0; i < 3; i++)
        {
            balancedHabits.RecordHumanShot(true, ShotType.High);
            balancedHabits.RecordHumanShot(true, ShotType.Flat);
            balancedHabits.RecordHumanShot(true, ShotType.Smash);
        }
        for (int i = 0; i < 7; i++) dominantHabits.RecordHumanShot(true, ShotType.High);
        dominantHabits.RecordHumanShot(true, ShotType.Flat);
        dominantHabits.RecordHumanShot(true, ShotType.Smash);

        float emptyTarget = AiTargetForProfile(tuning, balance, new ProfileData());
        float oneSampleTarget = AiTargetForProfile(tuning, balance, oneSample);
        float balancedTarget = AiTargetForProfile(tuning, balance, balancedHabits);
        float dominantTarget = AiTargetForProfile(tuning, balance, dominantHabits);
        Require(errors, Mathf.Abs(oneSampleTarget - emptyTarget) < 0.001f, "AI habit check failed: one sample should not shift positioning.");
        Require(errors, Mathf.Abs(balancedTarget - emptyTarget) < 0.001f, "AI habit check failed: balanced habits should not shift positioning.");
        Require(errors, dominantTarget > emptyTarget + tuning.habitOffset * 0.9f, "AI habit check failed: clear dominant habit should shift positioning.");

        int originalDropSamples = balancedHabits.TotalAiSamples();
        int originalRecentDropSamples = balancedHabits.RecentAiSamples();
        balancedHabits.RecordHumanShot(true, ShotType.Drop);
        Require(errors, balancedHabits.TotalAiSamples() == originalDropSamples, "AI habit check failed: drop shots should not be misclassified as flat shots.");
        Require(errors, balancedHabits.RecentAiSamples() == originalRecentDropSamples, "AI habit check failed: unsupported drops should not enter recent memory.");

        ProfileData changedHabits = new ProfileData();
        for (int i = 0; i < tuning.habitRecentWindowSamples; i++) changedHabits.RecordHumanShot(true, ShotType.High, tuning.habitRecentWindowSamples);
        for (int i = 0; i < tuning.habitRecentWindowSamples; i++) changedHabits.RecordHumanShot(true, ShotType.Smash, tuning.habitRecentWindowSamples);
        Require(errors, changedHabits.TotalAiSamples() == tuning.habitRecentWindowSamples * 2, "AI recent-memory check failed: lifetime history should retain both playstyles.");
        Require(errors, changedHabits.RecentAiSamples() == tuning.habitRecentWindowSamples && changedHabits.aiSmashRatio > 0.999f && changedHabits.aiHighRatio < 0.001f, "AI recent-memory check failed: adaptation should follow the latest full playstyle window.");
        Require(errors, !FireChampionAiController.ShouldRecordHumanShot(GameMode.Tutorial, Side.Left), "AI habit check failed: tutorial shots should not enter competitive memory.");
        Require(errors, FireChampionAiController.ShouldRecordHumanShot(GameMode.QuickAi, Side.Left), "AI habit check failed: primary-player quick-match shots should be recorded.");

        UnityEngine.Random.State randomState = UnityEngine.Random.state;
        int reactions30 = AiOpportunityResultAtFrameRate(balance, 30, 24680);
        int reactions60 = AiOpportunityResultAtFrameRate(balance, 60, 24680);
        int reactions144 = AiOpportunityResultAtFrameRate(balance, 144, 24680);
        UnityEngine.Random.state = randomState;
        Require(errors, reactions30 == reactions60 && reactions60 == reactions144, "AI opportunity check failed: jump/swing result changed with frame rate.");

        CharacterConfig[] roster = balance.CreateCharacterRoster();
        CharacterConfig core = FindCharacter(roster, "CORE");
        CharacterConfig dash = FindCharacter(roster, "DASH");
        CharacterConfig heavy = FindCharacter(roster, "HEAVY");
        CharacterConfig trick = FindCharacter(roster, "TRICK");
        BalanceAiRoleStyle coreStyle = FireChampionAiRoleTactics.Resolve(tuning, core);
        BalanceAiRoleStyle dashStyle = FireChampionAiRoleTactics.Resolve(tuning, dash);
        BalanceAiRoleStyle heavyStyle = FireChampionAiRoleTactics.Resolve(tuning, heavy);
        BalanceAiRoleStyle trickStyle = FireChampionAiRoleTactics.Resolve(tuning, trick);
        Require(errors, heavyStyle.smashChanceMultiplier > coreStyle.smashChanceMultiplier, "AI role tactics check failed: HEAVY should have a stronger smash bias than CORE.");
        Require(errors, trickStyle.dropChanceMultiplier > coreStyle.dropChanceMultiplier, "AI role tactics check failed: TRICK should have a stronger drop bias than CORE.");
        Require(errors, dashStyle.liftChanceMultiplier < coreStyle.liftChanceMultiplier, "AI role tactics check failed: DASH should lift less often and preserve fast pressure.");

        Require(errors, !FireChampionAiRoleTactics.IsUsefulSkillWindow(tuning, core, false, 0.2f, 10.0f), "AI skill-window check failed: a non-incoming shuttle should never trigger a normal skill.");
        Require(errors, !FireChampionAiRoleTactics.IsUsefulSkillWindow(tuning, core, true, tuning.skillThreatDistance * 2.0f, 0.0f), "AI skill-window check failed: a distant incoming shuttle without reposition pressure should not trigger a normal skill.");
        Require(errors, FireChampionAiRoleTactics.IsUsefulSkillWindow(tuning, core, true, 0.5f, 0.0f), "AI skill-window check failed: a close incoming shuttle should allow a normal skill.");
        Require(errors, FireChampionAiRoleTactics.IsUsefulSkillWindow(tuning, dash, true, tuning.skillThreatDistance * 2.0f, 1.0f), "AI skill-window check failed: DASH should use mobility skill for meaningful reposition pressure.");

        UnityEngine.Random.State roleRandomState = UnityEngine.Random.state;
        int coreDrops = CountRoleShotDecisions(balance, core, true, 2048, 7361);
        int trickDrops = CountRoleShotDecisions(balance, trick, true, 2048, 7361);
        int coreSmashes = CountRoleShotDecisions(balance, core, false, 2048, 9127);
        int heavySmashes = CountRoleShotDecisions(balance, heavy, false, 2048, 9127);
        UnityEngine.Random.state = roleRandomState;
        Require(errors, trickDrops > coreDrops + 150, "AI role tactics check failed: TRICK drop distribution should materially exceed CORE. core=" + coreDrops + ", trick=" + trickDrops);
        Require(errors, heavySmashes > coreSmashes + 100, "AI role tactics check failed: HEAVY smash distribution should materially exceed CORE. core=" + coreSmashes + ", heavy=" + heavySmashes);

        Require(errors, roster[TournamentProgression.CharacterIndexForRound(roster, 0, 0)].code == "DASH", "Tournament role check failed: rooftop opponent should use DASH.");
        Require(errors, roster[TournamentProgression.CharacterIndexForRound(roster, 1, 0)].code == "HEAVY", "Tournament role check failed: dojo opponent should use HEAVY.");
        Require(errors, roster[TournamentProgression.CharacterIndexForRound(roster, 2, 0)].code == "TRICK", "Tournament role check failed: future opponent should use TRICK.");
        Debug.Log("Fire Champion AI controller validation passed.");
    }

    private static float AiTargetForProfile(BalanceAi tuning, FireChampionBalanceConfig balance, ProfileData profile)
    {
        PlayerActor ai = new PlayerActor(Side.Right, 0, 3.0f) { aiDifficulty = 1.0f, aiThinkTimer = 0.0f };
        PlayerActor opponent = new PlayerActor(Side.Left, 0, -3.0f);
        FireChampionAiContext context = new FireChampionAiContext
        {
            tuning = tuning,
            gameplay = balance.gameplay,
            rules = RulesetConfig.Standard(),
            character = balance.CreateCharacterRoster()[0],
            profile = profile,
            shuttle = new ShuttleState { position = new Vector2(-3.0f, 1.0f), velocity = new Vector2(-1.0f, 0.0f) },
            racketPosition = new Vector2(ai.x, 1.2f),
            courtWind = Vector2.zero,
            gravity = -9.4f,
            shuttleDrag = 0.72f,
            courtSpeedMultiplier = 1.0f,
            courtHalfWidth = balance.gameplay.court.courtHalfWidth,
            bannerTimer = 1.0f,
            deltaTime = 0.016f
        };
        FireChampionAiController.BuildInput(ai, opponent, context);
        return ai.aiTargetX;
    }

    private static int AiOpportunityResultAtFrameRate(FireChampionBalanceConfig balance, int framesPerSecond, int seed)
    {
        UnityEngine.Random.InitState(seed);
        BalanceAi tuning = new BalanceAi
        {
            randomMistakeChanceEasy = 0.0f,
            randomMistakeChanceHard = 0.0f,
            jumpChanceEasy = 0.52f,
            jumpChanceHard = 0.52f,
            smashPrepChanceEasy = 0.52f,
            smashPrepChanceHard = 0.52f,
            swingChanceEasy = 0.52f,
            swingChanceHard = 0.52f
        };
        PlayerActor ai = new PlayerActor(Side.Right, 0, 3.0f)
        {
            aiDifficulty = 0.5f,
            aiThinkTimer = 999.0f,
            aiTargetX = 3.0f
        };
        PlayerActor opponent = new PlayerActor(Side.Left, 0, -3.0f);
        float deltaTime = 1.0f / framesPerSecond;
        FireChampionAiContext context = new FireChampionAiContext
        {
            tuning = tuning,
            gameplay = balance.gameplay,
            rules = RulesetConfig.Standard(),
            character = balance.CreateCharacterRoster()[0],
            profile = new ProfileData(),
            shuttle = new ShuttleState { position = new Vector2(3.0f, 1.7f), velocity = new Vector2(1.0f, 0.0f) },
            racketPosition = new Vector2(3.0f, 1.7f),
            courtHalfWidth = balance.gameplay.court.courtHalfWidth,
            gravity = -9.4f,
            shuttleDrag = 0.72f,
            courtSpeedMultiplier = 1.0f,
            bannerTimer = 1.0f,
            deltaTime = deltaTime
        };

        int result = 0;
        int frames = Mathf.CeilToInt(0.1f * framesPerSecond);
        for (int i = 0; i < frames; i++)
        {
            FireChampionAiDecision decision = FireChampionAiController.BuildInput(ai, opponent, context);
            if (decision.input.jumpPressed) result |= 1;
            if (decision.input.swingPressed) result |= 2;
        }

        return result;
    }

    private static int CountRoleShotDecisions(FireChampionBalanceConfig balance, CharacterConfig character, bool dropScenario, int trials, int seed)
    {
        UnityEngine.Random.InitState(seed);
        BalanceAi tuning = new BalanceAi
        {
            randomMistakeChanceEasy = 0.0f,
            randomMistakeChanceHard = 0.0f,
            jumpBallY = 10.0f,
            swingChanceEasy = 1.0f,
            swingChanceHard = 1.0f,
            tacticalDropChanceEasy = dropScenario ? 0.30f : 0.0f,
            tacticalDropChanceHard = dropScenario ? 0.30f : 0.0f,
            tacticalLiftChanceEasy = 0.0f,
            tacticalLiftChanceHard = 0.0f,
            smashChanceEasy = dropScenario ? 0.0f : 0.30f,
            smashChanceHard = dropScenario ? 0.0f : 0.30f,
            opponentOutSmashBonus = 0.0f,
            pressureSmashChanceBonus = 0.0f,
            randomLiftChanceEasy = 0.0f,
            randomLiftChanceHard = 0.0f,
            skillUseChanceEasy = 0.0f,
            skillUseChanceHard = 0.0f,
            adaptationBannerChancePerSecond = 0.0f
        };

        int count = 0;
        for (int i = 0; i < trials; i++)
        {
            PlayerActor ai = new PlayerActor(Side.Right, 0, 3.0f)
            {
                aiDifficulty = 1.0f,
                aiThinkTimer = 999.0f,
                aiTargetX = 3.0f
            };
            PlayerActor opponent = new PlayerActor(Side.Left, 0, dropScenario ? -4.5f : -2.5f);
            FireChampionAiContext context = new FireChampionAiContext
            {
                tuning = tuning,
                gameplay = balance.gameplay,
                rules = RulesetConfig.Standard(),
                character = character,
                profile = new ProfileData(),
                shuttle = new ShuttleState
                {
                    position = new Vector2(3.0f, dropScenario ? 1.2f : 2.0f),
                    velocity = new Vector2(1.0f, 0.0f)
                },
                racketPosition = new Vector2(3.0f, dropScenario ? 1.2f : 2.0f),
                courtHalfWidth = balance.gameplay.court.courtHalfWidth,
                gravity = -9.4f,
                shuttleDrag = 0.72f,
                courtSpeedMultiplier = 1.0f,
                bannerTimer = 1.0f,
                deltaTime = 1.0f / 60.0f
            };

            FireChampionAiDecision decision = FireChampionAiController.BuildInput(ai, opponent, context);
            if (dropScenario ? decision.input.dropIntent : decision.input.vertical < 0)
            {
                count++;
            }
        }

        return count;
    }

    private static void ValidateAiSimulation(List<string> errors)
    {
        FireChampionBalanceConfig balance = FireChampionBalanceConfig.Load();
        FireChampionAiSimulationReport report = FireChampionAiSimulation.Run(balance);
        int expectedCharacterCourts = report.characterCount * report.courtCount;
        Require(errors, report.characterCount >= 4, "AI simulation check failed: expected at least four characters.");
        Require(errors, report.courtCount >= 3, "AI simulation check failed: expected at least three courts.");
        Require(errors, report.scenarioCount >= expectedCharacterCourts * 5, "AI simulation check failed: not enough scripted scenarios ran.");
        Require(errors, report.movementDecisions >= expectedCharacterCourts, "AI simulation check failed: home recovery scenarios should create movement decisions.");
        Require(errors, report.swingDecisions >= expectedCharacterCourts, "AI simulation check failed: reachable incoming shots should create swing decisions.");
        Require(errors, report.jumpDecisions >= expectedCharacterCourts, "AI simulation check failed: high incoming shots should create jump decisions.");
        Require(errors, report.tacticalDropDecisions >= Mathf.Max(1, expectedCharacterCourts / 2), "AI simulation check failed: role-weighted deep-opponent scenarios should retain broad tactical drop coverage.");
        Require(errors, report.skillDecisions >= expectedCharacterCourts, "AI simulation check failed: skill-ready incoming-threat scenarios should create skill decisions.");
        Require(errors, report.skillHoldDecisions >= expectedCharacterCourts, "AI simulation check failed: empowered high-shot scenarios should hold skill.");
        Require(errors, report.adaptationBannerDecisions >= expectedCharacterCourts, "AI simulation check failed: learned-habit scenarios should trigger adaptation banner decisions.");
        Require(errors, report.targetClampViolations == 0, "AI simulation check failed: target clamp violations = " + report.targetClampViolations + ".");
        Require(errors, report.rallyScenarioCount >= expectedCharacterCourts, "AI rally health check failed: expected one rally scenario per character/court.");
        Require(errors, report.rallyFrameCount >= expectedCharacterCourts * 300, "AI rally health check failed: too few rally frames ran.");
        Require(errors, report.rallyAiContacts >= expectedCharacterCourts, "AI rally health check failed: each character/court should produce at least one AI contact on average.");
        Require(errors, report.rallyFeederContacts >= expectedCharacterCourts, "AI rally health check failed: scripted feeder should keep rallies alive.");
        Require(errors, report.rallyLongestExchange >= 2, "AI rally health check failed: no multi-contact exchange was observed.");
        Require(errors, report.rallyTargetClampViolations == 0, "AI rally health check failed: target clamp violations = " + report.rallyTargetClampViolations + ".");
        Require(errors, report.rallyInvalidFrames == 0, "AI rally health check failed: invalid physics frames = " + report.rallyInvalidFrames + ".");
        Debug.Log("Fire Champion AI simulation passed: " + report.Summary());
    }

    private static void ValidateMatchFlow(List<string> errors)
    {
        ProfileData quickProfile = new ProfileData();
        MatchStats quickStats = new MatchStats();
        quickStats.smashWinners = 3;
        FireChampionMatchCompletion quick = FireChampionMatchFlow.ApplyCompletedMatch(quickProfile, GameMode.QuickAi, 0, Side.Left, 7, 4, 1, 0, quickStats);
        Require(errors, quick.playerWon, "Match flow check failed: left-side quick match should be a player win.");
        Require(errors, quickProfile.totalWins == 1 && quickProfile.totalLosses == 0, "Match flow check failed: quick win should update total wins.");
        Require(errors, quickProfile.badges >= 2, "Match flow check failed: first win and smash badge should be recorded.");
        Require(errors, quick.summaryTitle == "胜利！", "Match flow check failed: quick win summary title should be victory.");
        Require(errors, quick.summaryDetails.Contains("比分 7:4"), "Match flow check failed: quick summary should include final score.");

        ProfileData clientProfile = new ProfileData();
        FireChampionMatchCompletion clientWin = FireChampionMatchFlow.ApplyCompletedMatch(
            clientProfile,
            GameMode.NetworkClient,
            0,
            Side.Right,
            4,
            7,
            0,
            1,
            new MatchStats(),
            Side.Right);
        Require(errors, clientWin.playerWon && clientProfile.totalWins == 1, "Match flow check failed: right-side network client win should update local wins.");
        Require(errors, clientWin.summaryTitle == "胜利！", "Match flow check failed: right-side network client should receive a victory title.");

        ProfileData tournamentProfile = new ProfileData();
        tournamentProfile.StartTournamentRun(TournamentProgression.RoundCount);
        tournamentProfile.SetTournamentResumeRound(TournamentProgression.RoundCount - 1, TournamentProgression.RoundCount);
        FireChampionMatchCompletion tournament = FireChampionMatchFlow.ApplyCompletedMatch(
            tournamentProfile,
            GameMode.Tournament,
            TournamentProgression.RoundCount - 1,
            Side.Left,
            7,
            5,
            2,
            1,
            new MatchStats());
        Require(errors, tournament.playerWon, "Match flow check failed: final tournament win should be a player win.");
        Require(errors, tournamentProfile.tournamentWins == 1, "Match flow check failed: final tournament win should increment championships.");
        Require(errors, tournamentProfile.tournamentMedals >= TournamentProgression.RewardMedalsForRound(TournamentProgression.RoundCount - 1), "Match flow check failed: final tournament win should grant medals.");
        Require(errors, !tournamentProfile.HasActiveTournamentRun(TournamentProgression.RoundCount), "Match flow check failed: final tournament win should clear active run.");
        Require(errors, tournamentProfile.badges >= 3, "Match flow check failed: final tournament win should record champion badge.");
        Require(errors, tournament.summaryDetails.Contains("冠军"), "Match flow check failed: final tournament summary should mention championship.");
    }

    private static void ValidatePracticeShotTimeline(List<string> errors)
    {
        PracticeShotTimeline timeline = new PracticeShotTimeline();
        timeline.RecordContact(ShotType.Flat, 72, "稳定命中", "继续保持", 3);
        timeline.RecordContact(ShotType.Drop, 61, "稳定命中", "控制落点", 3);
        timeline.RecordContact(ShotType.Smash, 94, "甜区命中", "保持节奏", 3);
        timeline.RecordContact(ShotType.High, 48, "擦边命中", "提前站位", 3);

        Require(errors, timeline.Count == 3, "Practice timeline should trim to configured capacity.");
        Require(errors, timeline.Entries[0].sequence == 4, "Practice timeline should keep newest entries first.");
        timeline.RecordTargetResult(true, 0.2f);
        Require(errors, timeline.Entries[0].targetEvaluated && timeline.Entries[0].targetHit, "Practice timeline should write target hit to newest pending entry.");
        timeline.RecordTargetResult(false, 1.4f);
        Require(errors, timeline.Entries[1].targetEvaluated && !timeline.Entries[1].targetHit && timeline.Entries[1].targetMissMeters > 1.0f, "Practice timeline should write the next target result to the next pending entry.");
        timeline.Reset();
        Require(errors, timeline.Count == 0, "Practice timeline reset should clear all entries.");

        Debug.Log("Fire Champion practice timeline validation passed.");
    }

    private static void ValidatePracticePanelRenderer(List<string> errors)
    {
        PracticeShotTimeline timeline = new PracticeShotTimeline();
        timeline.RecordContact(ShotType.Flat, 72, "稳定命中", "继续保持", 4);
        timeline.RecordContact(ShotType.Drop, 84, "甜区命中", "控制落点", 4);
        timeline.RecordTargetResult(true, 0.2f);

        IReadOnlyList<string> rows = FireChampionPracticePanelRenderer.PracticeTimelineLines(timeline, 4);
        Require(errors, rows.Count == 2, "Practice panel check failed: renderer should expose two recent shot rows.");
        Require(errors, rows[0].Contains("短吊") && rows[0].Contains("落点命中"), "Practice panel check failed: newest target result row should be visible.");

        ProfileData profile = new ProfileData();
        profile.RecordPracticeSession(new PracticeSessionSummary
        {
            targetAttempts = 5,
            targetHits = 3,
            hitContacts = 4,
            sweetSpotHits = 2,
            solidHits = 1,
            bestCleanStreak = 3
        });

        Require(errors, FireChampionPracticePanelRenderer.PracticeTargetLine(null).Contains("0/0"), "Practice panel check failed: null drill target line should be safe.");
        Require(errors, FireChampionPracticePanelRenderer.PracticeHistoryLine(profile).Contains("练习历史: 1 段"), "Practice panel check failed: history line should include committed sessions.");
        Require(errors, FireChampionPracticePanelRenderer.PracticeHistoryFeelLine(profile).Contains("最佳连击 3"), "Practice panel check failed: feel history line should include best clean streak.");
        Require(errors, FireChampionPracticePanelRenderer.PracticeTimelineLines(new PracticeShotTimeline(), 4)[0].Contains("还没有记录"), "Practice panel check failed: empty timeline hint should be visible.");

        Debug.Log("Fire Champion practice panel renderer validation passed.");
    }

    private static void ValidateTutorialPanelRenderer(List<string> errors)
    {
        TutorialProgressTracker tracker = new TutorialProgressTracker();
        tracker.Reset(1);
        FireChampionTutorialPanelContext context = new FireChampionTutorialPanelContext
        {
            progress = tracker,
            waitingForServe = true,
            skillUses = 1,
            currentEnergy = 0.0f,
            maxEnergy = 3.0f
        };

        Require(errors, FireChampionTutorialPanelRenderer.HeaderText(tracker).Contains("交互教程 1/5"), "Tutorial panel check failed: header should show first step progress.");
        Require(errors, FireChampionTutorialPanelRenderer.InstructionText(tracker).Contains("A/D"), "Tutorial panel check failed: instruction should come from coach data.");
        Require(errors, FireChampionTutorialPanelRenderer.ProgressText(context).Contains("未完成"), "Tutorial panel check failed: progress line should show incomplete movement.");
        Require(errors, FireChampionTutorialPanelRenderer.HintText(tracker).Contains("实时亮起"), "Tutorial panel check failed: hint should come from coach data.");
        Require(errors, FireChampionTutorialPanelRenderer.KeyChipText("G", "技能").Contains("技能"), "Tutorial panel check failed: key chip label should include action text.");
        Require(errors, FireChampionTutorialPanelRenderer.RecoveryLine(tracker) == "", "Tutorial panel check failed: no recovery line should render before a hint exists.");

        tracker.UpdateCoachTimer(8.0f);
        Require(errors, FireChampionTutorialPanelRenderer.RecoveryLine(tracker).Contains("教练:"), "Tutorial panel check failed: recovery hint should render with coach label.");

        tracker.Advance("skip");
        context.progress = tracker;
        context.waitingForServe = false;
        Require(errors, FireChampionTutorialPanelRenderer.ProgressText(context).Contains("发球已完成"), "Tutorial panel check failed: serve progress should reflect non-serve state.");

        Debug.Log("Fire Champion tutorial panel renderer validation passed.");
    }

    private static void ValidateTournamentPanelRenderer(List<string> errors)
    {
        ProfileData profile = new ProfileData
        {
            tournamentRunsStarted = 2,
            tournamentRoundsWon = 3,
            tournamentMedals = 7
        };

        Require(errors, FireChampionTournamentPanelRenderer.HeaderText(1).Contains("半决赛"), "Tournament panel check failed: header should include current round label.");
        Require(errors, FireChampionTournamentPanelRenderer.OpponentLine(2).Contains("未来幻线"), "Tournament panel check failed: final opponent should be visible.");
        Require(errors, FireChampionTournamentPanelRenderer.ScoutingLine(0).Contains("速度型"), "Tournament panel check failed: scouting report should come from opponent data.");
        Require(errors, FireChampionTournamentPanelRenderer.BracketLine(0, 1).StartsWith("已晋级"), "Tournament panel check failed: past round should be marked advanced.");
        Require(errors, FireChampionTournamentPanelRenderer.BracketLine(1, 1).StartsWith("当前"), "Tournament panel check failed: current round should be marked current.");
        Require(errors, FireChampionTournamentPanelRenderer.BracketLine(2, 1).StartsWith("待挑战"), "Tournament panel check failed: future round should be pending.");
        Require(errors, FireChampionTournamentPanelRenderer.BracketLine(2, 1).Contains("+5 冠军奖牌"), "Tournament panel check failed: reward text should be visible.");
        Require(errors, FireChampionTournamentPanelRenderer.HistoryLine(profile).Contains("开赛 2") && FireChampionTournamentPanelRenderer.HistoryLine(profile).Contains("奖牌 7"), "Tournament panel check failed: history stats should be visible.");

        Debug.Log("Fire Champion tournament panel renderer validation passed.");
    }

    private static void ValidateSettingsPanelRenderer(List<string> errors)
    {
        ProfileData profile = new ProfileData
        {
            totalWins = 4,
            totalLosses = 2,
            badges = 3,
            tournamentMedals = 7
        };

        Require(errors, FireChampionSettingsPanelRenderer.NormalizeNickname("  Ace  ") == "Ace", "Settings panel check failed: nickname should trim whitespace.");
        Require(errors, FireChampionSettingsPanelRenderer.NormalizeNickname("").Equals("Player"), "Settings panel check failed: empty nickname should fall back to Player.");
        Require(errors, FireChampionSettingsPanelRenderer.NormalizeNickname("abcdefghijklmnopXYZ").Length == 16, "Settings panel check failed: nickname should clamp to 16 characters.");
        Require(errors, FireChampionSettingsPanelRenderer.DataDirectoryLine("F:/Game/FireChampionRecords").Contains("FireChampionRecords"), "Settings panel check failed: archive directory should be visible.");
        Require(errors, FireChampionSettingsPanelRenderer.StatusLine("已保存").Contains("已保存"), "Settings panel check failed: profile status should be visible.");
        Require(errors, FireChampionSettingsPanelRenderer.RecordLine(profile).Contains("4 胜") && FireChampionSettingsPanelRenderer.RecordLine(profile).Contains("奖牌 7"), "Settings panel check failed: record summary should include wins and medals.");
        Require(errors, FireChampionSettingsPanelRenderer.RebindPrompt(FireChampionInputMapper.P1Swing).Contains(FireChampionInputMapper.P1Swing), "Settings panel check failed: rebind prompt should include target.");
        Require(errors, FireChampionSettingsPanelRenderer.RebindPrompt("") == "", "Settings panel check failed: empty rebind target should not render a prompt.");
        Require(errors, FireChampionSettingsPanelRenderer.BindingButtonLabel(KeyCode.Space) == "Space", "Settings panel check failed: key label should use KeyCode text.");

        Debug.Log("Fire Champion settings panel renderer validation passed.");
    }

    private static void ValidateMainMenuRenderer(List<string> errors)
    {
        CharacterConfig[] roster = CharacterConfig.CreateDefaultRoster();
        CosmeticConfig[] cosmetics = CosmeticConfig.CreateDefaultCosmetics();
        ProfileData profile = new ProfileData
        {
            nickname = "Ace",
            totalWins = 6,
            badges = 2,
            selectedLeftCosmetic = 0
        };

        Require(errors, roster != null && roster.Length > 0, "Main menu renderer check failed: default roster missing.");
        Require(errors, cosmetics != null && cosmetics.Length > 0, "Main menu renderer check failed: default cosmetics missing.");
        if (roster != null && roster.Length > 0)
        {
            string characterText = FireChampionMainMenuRenderer.CharacterButtonText(roster[0]);
            Require(errors, characterText.Contains(roster[0].code) && characterText.Contains(roster[0].displayName), "Main menu renderer check failed: character button should include code and display name.");
        }

        if (cosmetics != null && cosmetics.Length > 0)
        {
            string cosmeticText = FireChampionMainMenuRenderer.CosmeticButtonText(cosmetics, 0);
            Require(errors, cosmeticText.Contains(cosmetics[0].displayName), "Main menu renderer check failed: cosmetic button should include display name.");
        }

        Require(errors, FireChampionMainMenuRenderer.ArchiveLine("F:/Game/FireChampionRecords").Contains("FireChampionRecords"), "Main menu renderer check failed: archive line should expose save folder.");
        Require(errors, FireChampionMainMenuRenderer.ArchiveStatusLine("ready").Contains("ready"), "Main menu renderer check failed: archive status line should expose status.");
        Require(errors, FireChampionMainMenuRenderer.ProfileSummaryLine(profile).Contains("Ace") && FireChampionMainMenuRenderer.ProfileSummaryLine(profile).Contains("6"), "Main menu renderer check failed: profile summary should include nickname and wins.");
        Require(errors, Mathf.Approximately(FireChampionMainMenuRenderer.Ability01(-10.0f, 0.0f, 1.0f), 0.0f), "Main menu renderer check failed: ability value should clamp low.");
        Require(errors, Mathf.Approximately(FireChampionMainMenuRenderer.Ability01(10.0f, 0.0f, 1.0f), 1.0f), "Main menu renderer check failed: ability value should clamp high.");

        Debug.Log("Fire Champion main menu renderer validation passed.");
    }

    private static void ValidateNetworkMenuRenderer(List<string> errors)
    {
        BalanceNetwork tuning = new BalanceNetwork();
        RulesetConfig rules = RulesetConfig.Standard();
        rules.pointsToWin = 9;
        rules.energyMultiplier = 1.25f;
        rules.ballSpeedMultiplier = 1.10f;

        Require(errors, FireChampionNetworkMenuRenderer.ClampPort("bad", tuning.defaultPort, tuning.portMin, tuning.portMax) == tuning.defaultPort, "Network menu check failed: invalid port should fall back to default.");
        Require(errors, FireChampionNetworkMenuRenderer.ClampPort("1", tuning.defaultPort, tuning.portMin, tuning.portMax) == tuning.portMin, "Network menu check failed: low port should clamp to minimum.");
        Require(errors, FireChampionNetworkMenuRenderer.ClampPort("999999", tuning.defaultPort, tuning.portMin, tuning.portMax) == tuning.portMax, "Network menu check failed: high port should clamp to maximum.");
        Require(errors, FireChampionNetworkMenuRenderer.NormalizePortText("1", tuning.defaultPort, tuning.portMin, tuning.portMax) == tuning.portMin.ToString(CultureInfo.InvariantCulture), "Network menu check failed: normalized port text should use clamped value.");
        Require(errors, FireChampionNetworkMenuRenderer.ConnectionTargetLine("192.168.1.5", 27777).Contains("192.168.1.5:27777"), "Network menu check failed: connection target should include ip and port.");
        Require(errors, FireChampionNetworkMenuRenderer.StatusLine("ready").Contains("ready"), "Network menu check failed: status line should include network status.");
        Require(errors, FireChampionNetworkMenuRenderer.RulesSummaryLine(rules).Contains("9") && FireChampionNetworkMenuRenderer.RulesSummaryLine(rules).Contains("1.25"), "Network menu check failed: rules summary should include target points and multipliers.");

        Debug.Log("Fire Champion network menu renderer validation passed.");
    }

    private static void ValidateWorldSceneRenderer(List<string> errors)
    {
        Require(errors, FireChampionWorldSceneRenderer.ShouldShowServePrompt(ScreenState.Playing, true), "World scene renderer check failed: playing serve wait should show prompt.");
        Require(errors, !FireChampionWorldSceneRenderer.ShouldShowServePrompt(ScreenState.MainMenu, true), "World scene renderer check failed: menu state should hide serve prompt.");
        Require(errors, !FireChampionWorldSceneRenderer.ShouldShowServePrompt(ScreenState.Playing, false), "World scene renderer check failed: non-serve wait should hide prompt.");
        Require(errors, FireChampionWorldSceneRenderer.ServePromptText(Side.Left, true).Contains("P1"), "World scene renderer check failed: left serve prompt should identify P1.");
        Require(errors, FireChampionWorldSceneRenderer.ServePromptText(Side.Right, true).Contains("AI"), "World scene renderer check failed: AI serve prompt should identify AI.");
        Require(errors, FireChampionWorldSceneRenderer.ServePromptText(Side.Right, false).Contains("P2") && !FireChampionWorldSceneRenderer.ServePromptText(Side.Right, false).Contains("AI"), "World scene renderer check failed: local P2 serve prompt should not claim AI.");

        Rect prompt = FireChampionWorldSceneRenderer.ServePromptRect(1280.0f);
        Require(errors, Mathf.Approximately(prompt.x, 550.0f) && Mathf.Approximately(prompt.width, 180.0f), "World scene renderer check failed: serve prompt should stay centered at 1280 width.");

        Debug.Log("Fire Champion world scene renderer validation passed.");
    }

    private static void ValidateHudRenderer(List<string> errors)
    {
        ValidateHudLayout(errors, 960.0f);
        ValidateHudLayout(errors, 1024.0f);
        ValidateHudLayout(errors, 1280.0f);
        ValidateHudLayout(errors, 1920.0f);
        Debug.Log("Fire Champion HUD renderer validation passed.");
    }

    private static void ValidateHudLayout(List<string> errors, float width)
    {
        FireChampionHudLayout layout = FireChampionHudRenderer.Layout(width);
        Require(errors, layout.scorePanel.width > 0 && layout.scorePanel.height > 0, "HUD renderer check failed: score panel must be positive at " + width + " width.");
        Require(errors, layout.leftEnergyPanel.width > 0 && layout.rightEnergyPanel.width > 0, "HUD renderer check failed: energy panels must be positive at " + width + " width.");
        Require(errors, layout.scorePanel.xMin >= 0 && layout.scorePanel.xMax <= width, "HUD renderer check failed: score panel should stay inside screen at " + width + " width.");
        Require(errors, layout.leftEnergyPanel.xMin >= 0 && layout.leftEnergyPanel.xMax <= width, "HUD renderer check failed: left energy panel should stay inside screen at " + width + " width.");
        Require(errors, layout.rightEnergyPanel.xMin >= 0 && layout.rightEnergyPanel.xMax <= width, "HUD renderer check failed: right energy panel should stay inside screen at " + width + " width.");
        Require(errors, !layout.scorePanel.Overlaps(layout.leftEnergyPanel), "HUD renderer check failed: score panel should not overlap left energy panel at " + width + " width.");
        Require(errors, !layout.scorePanel.Overlaps(layout.rightEnergyPanel), "HUD renderer check failed: score panel should not overlap right energy panel at " + width + " width.");
        Require(errors, layout.narrowHud == (width < 1120.0f), "HUD renderer check failed: narrow HUD breakpoint mismatch at " + width + " width.");

        Rect[] energyPanels = { layout.leftEnergyPanel, layout.rightEnergyPanel };
        for (int panelIndex = 0; panelIndex < energyPanels.Length; panelIndex++)
        {
            Rect energyPanel = energyPanels[panelIndex];
            Rect title = FireChampionHudRenderer.EnergyTitleRect(energyPanel);
            Rect segmentBand = FireChampionHudRenderer.EnergySegmentBandRect(energyPanel);
            Require(
                errors,
                title.xMin >= energyPanel.xMin && title.xMax <= energyPanel.xMax &&
                title.yMin >= energyPanel.yMin && title.yMax <= energyPanel.yMax,
                "HUD renderer check failed: energy title should stay inside panel at " + width + " width.");
            Require(
                errors,
                segmentBand.xMin >= energyPanel.xMin && segmentBand.xMax <= energyPanel.xMax &&
                segmentBand.yMin >= energyPanel.yMin && segmentBand.yMax <= energyPanel.yMax,
                "HUD renderer check failed: energy segments should stay inside panel at " + width + " width.");
            Require(errors, !title.Overlaps(segmentBand), "HUD renderer check failed: energy title should not overlap segments at " + width + " width.");

            Rect previousSegment = new Rect();
            for (int segmentIndex = 0; segmentIndex < 3; segmentIndex++)
            {
                Rect segment = FireChampionHudRenderer.EnergySegmentRect(energyPanel, segmentIndex, 3);
                Require(errors, segment.width > 0.0f && segment.height > 0.0f, "HUD renderer check failed: energy segment must be positive at " + width + " width.");
                Require(
                    errors,
                    segment.xMin >= segmentBand.xMin && segment.xMax <= segmentBand.xMax &&
                    segment.yMin >= segmentBand.yMin && segment.yMax <= segmentBand.yMax,
                    "HUD renderer check failed: energy segment should stay inside its band at " + width + " width.");
                if (segmentIndex > 0)
                {
                    Require(errors, !previousSegment.Overlaps(segment), "HUD renderer check failed: energy segments should not overlap at " + width + " width.");
                }

                previousSegment = segment;
            }
        }
    }

    private static void ValidateVfxSystem(List<string> errors, BalanceFeedbackTuning feedback)
    {
        Require(errors, feedback != null, "VFX system check failed: feedback tuning is missing.");
        if (feedback == null)
        {
            return;
        }

        FireChampionVfxSystem system = new FireChampionVfxSystem();
        for (int i = 0; i < feedback.maxVfxEvents + 3; i++)
        {
            system.SpawnHit(Vector2.zero, ShotType.Flat, true, Color.white, 1, feedback);
        }

        Require(errors, system.Events.Count == feedback.maxVfxEvents, "VFX system check failed: event cap should trim oldest effects.");
        system.Clear();

        system.SpawnHit(Vector2.zero, ShotType.Flat, true, Color.white, 1, feedback);
        system.SpawnHit(Vector2.right, ShotType.Smash, false, Color.red, -1, feedback);
        system.SpawnScore(Vector2.up, Color.cyan, true, feedback);
        system.SpawnSkill(Vector2.one, Color.magenta, 1, feedback);
        Require(errors, system.Events.Count == 4, "VFX system check failed: expected four spawned VFX events.");
        Require(errors, system.Events[0].duration > 0.0f && system.Events[0].radius > 0.0f, "VFX system check failed: event timing/radius should be positive.");
        system.Update(Mathf.Max(feedback.scoreVfxDuration, feedback.skillVfxDuration) + 0.5f);
        Require(errors, system.Events.Count == 0, "VFX system check failed: expired events should be removed.");
        Debug.Log("Fire Champion VFX system validation passed.");
    }

    private static void ValidateSummaryRenderer(List<string> errors)
    {
        Require(errors,
            FireChampionSummaryRenderer.PrimaryActionForState(GameMode.Tournament, true, false) == FireChampionSummaryAction.NextTournamentMatch,
            "Summary renderer check failed: tournament win before final should continue to next match.");
        Require(errors,
            FireChampionSummaryRenderer.PrimaryActionForState(GameMode.Tournament, true, true) == FireChampionSummaryAction.RestartTournament,
            "Summary renderer check failed: completed tournament should offer restart.");
        Require(errors,
            FireChampionSummaryRenderer.PrimaryActionForState(GameMode.NetworkClient, false, false) == FireChampionSummaryAction.NetworkMenu,
            "Summary renderer check failed: network client summary should return to network menu.");
        Require(errors,
            FireChampionSummaryRenderer.PrimaryActionForState(GameMode.QuickAi, false, false) == FireChampionSummaryAction.Rematch,
            "Summary renderer check failed: quick match summary should offer rematch.");
        Require(errors,
            !string.IsNullOrEmpty(FireChampionSummaryRenderer.PrimaryButtonLabel(FireChampionSummaryAction.Rematch)),
            "Summary renderer check failed: primary summary action label should not be empty.");

        MatchStats stats = new MatchStats();
        stats.longestRally = 9;
        stats.smashWinners = 3;
        stats.errors = 2;
        stats.skillsUsed = 4;
        stats.serveFaults = 1;
        Require(errors, FireChampionSummaryRenderer.LongestRallyLine(stats).Contains("9"), "Summary renderer check failed: longest rally line should include rally count.");
        Require(errors, FireChampionSummaryRenderer.ScoreQualityLine(stats).Contains("3") && FireChampionSummaryRenderer.ScoreQualityLine(stats).Contains("2"), "Summary renderer check failed: score-quality line should include smash winners and errors.");
        Require(errors, FireChampionSummaryRenderer.SkillServeLine(null).Contains("0"), "Summary renderer check failed: stat lines should be safe for null stats.");
        Debug.Log("Fire Champion summary renderer validation passed.");
    }

    private static void ValidateNetworkLoopback(List<string> errors)
    {
        FireChampionNetworkLoopbackQaResult result = FireChampionNetworkLoopbackQa.Run();
        Require(errors, result.passed, "Network loopback check failed: " + result.BuildReport());
        Require(errors, result.reconnectPassed && result.roundsCompleted == 2, "Network reconnect check failed: " + result.BuildReport());
        Require(errors,
            result.hostDiagnostics != null
                && result.clientDiagnostics != null
                && result.hostDiagnostics.receivedInputs >= result.requiredBurstPackets
                && result.clientDiagnostics.receivedSnapshots >= result.requiredBurstPackets,
            "Network burst-traffic check failed: " + result.BuildReport());
        if (result.passed)
        {
            Debug.Log("Fire Champion network loopback validation passed: " + result.BuildReport());
        }
    }

    private static void ValidateTutorialProgress(List<string> errors)
    {
        int errorCountBefore = errors.Count;
        Require(errors, TutorialCoachData.StepCount == 5, "Tutorial check failed: expected five coach steps.");
        for (int i = 0; i < TutorialCoachData.StepCount; i++)
        {
            TutorialCoachStep step = TutorialCoachData.Step(i);
            Require(errors, !string.IsNullOrEmpty(step.title), "Tutorial check failed: missing title at step " + i + ".");
            Require(errors, !string.IsNullOrEmpty(step.instruction), "Tutorial check failed: missing instruction at step " + i + ".");
            Require(errors, !string.IsNullOrEmpty(step.hint), "Tutorial check failed: missing hint at step " + i + ".");
            Require(errors, !string.IsNullOrEmpty(step.stuckHint), "Tutorial check failed: missing stuck hint at step " + i + ".");
            Require(errors, !string.IsNullOrEmpty(step.markerLabel), "Tutorial check failed: missing marker label at step " + i + ".");
            Require(errors, step.markerRadius > 0.0f, "Tutorial check failed: marker radius must be positive at step " + i + ".");
        }

        TutorialProgressTracker tracker = new TutorialProgressTracker();
        tracker.Reset(2);
        Require(errors, tracker.Step == 0 && !tracker.IsComplete, "Tutorial check failed: reset should start at movement step.");
        Require(errors, tracker.ProgressText(true, 2, 0.0f, 3.0f).Contains("未完成"), "Tutorial check failed: reset progress text should show incomplete movement.");

        tracker.RecordInput(new GameInput { horizontal = 1 });
        Require(errors, !tracker.Evaluate(true, Side.Right, 2).advanced, "Tutorial check failed: movement alone should not complete step 0.");
        tracker.RecordInput(new GameInput { jumpPressed = true });
        TutorialProgressResult result = tracker.Evaluate(true, Side.Right, 2);
        Require(errors, result.advanced && tracker.Step == 1 && result.message.Contains("移动"), "Tutorial check failed: movement+jump should advance to serve step.");

        tracker.UpdateCoachTimer(8.0f);
        Require(errors, tracker.RecoveryHint.Contains(TutorialCoachData.Step(1).stuckHint), "Tutorial check failed: stuck hint should appear after the delay.");
        tracker.MarkFailure("界外");
        tracker.UpdateCoachTimer(0.0f);
        Require(errors, tracker.RecoveryHint.Contains("刚才界外"), "Tutorial check failed: failure recovery hint should include the reason.");

        result = tracker.Evaluate(false, Side.Left, 2);
        Require(errors, result.advanced && tracker.Step == 2 && result.message.Contains("发球"), "Tutorial check failed: successful serve should advance to hit step.");

        tracker.RecordLeftHit(ShotType.Flat);
        result = tracker.Evaluate(false, Side.Left, 2);
        Require(errors, result.advanced && tracker.Step == 3 && tracker.ProgressText(false, 2, 0.0f, 3.0f).Contains("平抽"), "Tutorial check failed: first left hit should advance to smash step and report the last shot.");
        Require(errors, !tracker.Evaluate(false, Side.Left, 2).advanced, "Tutorial check failed: a flat hit should not complete the smash step.");

        tracker.RecordLeftHit(ShotType.Smash);
        result = tracker.Evaluate(false, Side.Left, 2);
        Require(errors, result.advanced && tracker.Step == 4 && result.message.Contains("扣杀"), "Tutorial check failed: smash should advance to skill step.");
        Require(errors, !tracker.Evaluate(false, Side.Left, 2).advanced, "Tutorial check failed: skill step should wait for a new skill use.");

        result = tracker.Evaluate(false, Side.Left, 3);
        Require(errors, result.advanced && result.completed && tracker.IsComplete, "Tutorial check failed: skill use should complete the tutorial.");
        Require(errors, tracker.InstructionText().Contains("教程完成"), "Tutorial check failed: completion instruction text should be shown.");
        Require(errors, tracker.ProgressText(false, 3, 1.0f, 3.0f).Contains("教程完成"), "Tutorial check failed: completion progress text should be shown.");
        Require(errors, tracker.HintText().Contains("快速比赛"), "Tutorial check failed: completion hint should point to the next play mode.");

        tracker.Reset(5);
        Require(errors, tracker.Step == 0 && !tracker.Evaluate(false, Side.Left, 5).advanced, "Tutorial check failed: reset should clear prior completion and skill baseline.");
        if (errors.Count == errorCountBefore)
        {
            Debug.Log("Fire Champion tutorial progress validation passed.");
        }
    }

    private static void Require(List<string> errors, bool condition, string message)
    {
        if (!condition)
        {
            errors.Add(message);
        }
    }
}
#endif
