using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class FireChampionSettingsSaveReloadQaConfig
{
    public string reportPath = "";
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(reportPath); }
    }
}

public sealed class FireChampionSettingsSaveReloadQaResult
{
    public bool saveSucceeded;
    public bool loadSucceeded;
    public bool fixtureMatches;
    public bool recentHabitHistoryMatches;
    public bool backupCreated;
    public bool corruptionRecoverySucceeded;
    public bool primaryRepairSucceeded;
    public bool directoryOutsideLocalLow;
    public bool tempDirectoryCleaned;
    public string tempDirectory = "";
    public string profilePath = "";
    public string status = "";

    public bool Passed
    {
        get { return saveSucceeded && loadSucceeded && fixtureMatches && recentHabitHistoryMatches && backupCreated && corruptionRecoverySucceeded && primaryRepairSucceeded && directoryOutsideLocalLow && tempDirectoryCleaned; }
    }
}

public static class FireChampionSettingsSaveReloadQa
{
    public const string ReportArgumentName = "-firechampion-qa-settings-save-report";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-settings-save";

    public static FireChampionSettingsSaveReloadQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionSettingsSaveReloadQaConfig Parse(string[] args)
    {
        FireChampionSettingsSaveReloadQaConfig config = new FireChampionSettingsSaveReloadQaConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampionqasettingssavereport" || current == "firechampion-qa-settings-save-report")
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-settings-save-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.reportPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampionqaexitaftersettingssave" || current == "firechampion-qa-exit-after-settings-save")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static IEnumerator RunAndMaybeQuit(FireChampionSettingsSaveReloadQaConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        yield return null;

        string reportDirectory = Path.GetDirectoryName(config.reportPath);
        if (!string.IsNullOrEmpty(reportDirectory))
        {
            Directory.CreateDirectory(reportDirectory);
        }

        string tempDirectory = Path.Combine(string.IsNullOrEmpty(reportDirectory) ? Application.temporaryCachePath : reportDirectory, "FireChampionSettingsSaveReloadQa");
        FireChampionSettingsSaveReloadQaResult result = RunCheck(tempDirectory);
        File.WriteAllText(config.reportPath, ReportText(result), Encoding.UTF8);
        Debug.Log("Fire Champion settings save/reload QA report written: " + config.reportPath);

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static FireChampionSettingsSaveReloadQaResult RunCheck(string tempDirectory)
    {
        FireChampionSettingsSaveReloadQaResult result = new FireChampionSettingsSaveReloadQaResult();
        result.tempDirectory = Path.GetFullPath(tempDirectory);
        result.profilePath = Path.Combine(result.tempDirectory, ProfileStore.FileName);

        try
        {
            if (Directory.Exists(result.tempDirectory))
            {
                Directory.Delete(result.tempDirectory, true);
            }

            ProfileData fixture = CreateFixture();
            result.saveSucceeded = ProfileStore.SaveToDirectory(fixture, result.tempDirectory);
            result.status = ProfileStore.LastStatus;
            ProfileData loaded = ProfileStore.LoadFromDirectory(result.tempDirectory);
            result.loadSucceeded = ProfileStore.LastOperationSucceeded;
            result.fixtureMatches = FixtureMatches(loaded);
            result.recentHabitHistoryMatches = RecentHabitHistoryMatches(loaded);
            string backupPath = result.profilePath + FireChampionAtomicFileStore.BackupSuffix;
            result.backupCreated = File.Exists(backupPath);

            File.WriteAllText(result.profilePath, "{\"nickname\":", Encoding.UTF8);
            ProfileData recovered = ProfileStore.LoadFromDirectory(result.tempDirectory);
            result.corruptionRecoverySucceeded = ProfileStore.LastOperationSucceeded
                && ProfileStore.LastRecoveryUsed
                && FixtureMatches(recovered);
            result.recentHabitHistoryMatches = result.recentHabitHistoryMatches && RecentHabitHistoryMatches(recovered);
            result.primaryRepairSucceeded = ProfileStore.LastPrimaryRepairSucceeded;

            if (File.Exists(backupPath))
            {
                File.Delete(backupPath);
            }

            ProfileData repairedPrimary = ProfileStore.LoadFromDirectory(result.tempDirectory);
            result.primaryRepairSucceeded = result.primaryRepairSucceeded
                && ProfileStore.LastOperationSucceeded
                && !ProfileStore.LastRecoveryUsed
                && FixtureMatches(repairedPrimary);
            result.recentHabitHistoryMatches = result.recentHabitHistoryMatches && RecentHabitHistoryMatches(repairedPrimary);
            result.status = ProfileStore.LastStatus;
            result.directoryOutsideLocalLow = !result.tempDirectory.ToLowerInvariant().Contains("locallow")
                && !ProfileStore.DataDirectory.ToLowerInvariant().Contains("locallow");
            return result;
        }
        catch (Exception ex)
        {
            result.status = "QA failed: " + ex.Message;
            return result;
        }
        finally
        {
            try
            {
                if (Directory.Exists(result.tempDirectory))
                {
                    Directory.Delete(result.tempDirectory, true);
                }

                result.tempDirectoryCleaned = !Directory.Exists(result.tempDirectory);
            }
            catch
            {
                // Cleanup failure should be visible through the report path, not crash Player QA.
                result.tempDirectoryCleaned = false;
            }
        }
    }

    public static string ReportText(FireChampionSettingsSaveReloadQaResult result)
    {
        FireChampionSettingsSaveReloadQaResult safe = result ?? new FireChampionSettingsSaveReloadQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Settings Save Reload QA");
        Append(builder, "passed", safe.Passed);
        Append(builder, "saveSucceeded", safe.saveSucceeded);
        Append(builder, "loadSucceeded", safe.loadSucceeded);
        Append(builder, "fixtureMatches", safe.fixtureMatches);
        Append(builder, "recentHabitHistoryMatches", safe.recentHabitHistoryMatches);
        Append(builder, "backupCreated", safe.backupCreated);
        Append(builder, "corruptionRecoverySucceeded", safe.corruptionRecoverySucceeded);
        Append(builder, "primaryRepairSucceeded", safe.primaryRepairSucceeded);
        Append(builder, "directoryOutsideLocalLow", safe.directoryOutsideLocalLow);
        Append(builder, "tempDirectoryCleaned", safe.tempDirectoryCleaned);
        builder.AppendLine("tempDirectory=" + safe.tempDirectory);
        builder.AppendLine("profilePath=" + safe.profilePath);
        builder.AppendLine("normalDataDirectory=" + ProfileStore.DataDirectory);
        builder.AppendLine("status=" + safe.status);
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    private static ProfileData CreateFixture()
    {
        ProfileData profile = new ProfileData();
        profile.nickname = "QASettingsSave";
        profile.masterVolume = 0.42f;
        profile.screenShake = false;
        profile.highContrast = true;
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
        profile.selectedCourt = 1;
        profile.selectedLeftCosmetic = 1;
        profile.selectedRightCosmetic = 2;
        profile.totalWins = 12;
        profile.totalLosses = 5;
        profile.badges = 7;
        profile.tournamentMedals = 9;
        profile.tournamentRunActive = true;
        profile.tournamentResumeRound = 1;
        profile.practiceSessions = 3;
        profile.practiceTargetAttempts = 18;
        profile.practiceTargetHits = 11;
        profile.aiHighSamples = 4;
        profile.aiFlatSamples = 7;
        profile.aiSmashSamples = 2;
        profile.aiHighRatio = 4.0f / 13.0f;
        profile.aiFlatRatio = 7.0f / 13.0f;
        profile.aiSmashRatio = 2.0f / 13.0f;
        profile.NormalizeAiMemory(FireChampionShotHabitMemory.FallbackWindowSamples);
        return profile;
    }

    private static bool FixtureMatches(ProfileData loaded)
    {
        if (loaded == null || loaded.p1 == null || loaded.p2 == null)
        {
            return false;
        }

        return loaded.nickname == "QASettingsSave"
            && Mathf.Approximately(loaded.masterVolume, 0.42f)
            && !loaded.screenShake
            && loaded.highContrast
            && loaded.p1.left == KeyCode.J
            && loaded.p1.swing == KeyCode.U
            && loaded.p2.left == KeyCode.Keypad4
            && loaded.p2.skill == KeyCode.Keypad2
            && loaded.selectedLeftCharacter == 2
            && loaded.selectedRightCharacter == 3
            && loaded.selectedCourt == 1
            && loaded.selectedLeftCosmetic == 1
            && loaded.selectedRightCosmetic == 2
            && loaded.totalWins == 12
            && loaded.totalLosses == 5
            && loaded.badges == 7
            && loaded.tournamentMedals == 9
            && loaded.tournamentRunActive
            && loaded.tournamentResumeRound == 1
            && loaded.practiceSessions == 3
            && loaded.practiceTargetAttempts == 18
            && loaded.practiceTargetHits == 11
            && loaded.aiHighSamples == 4
            && loaded.aiFlatSamples == 7
            && loaded.aiSmashSamples == 2
            && RecentHabitHistoryMatches(loaded);
    }

    private static bool RecentHabitHistoryMatches(ProfileData loaded)
    {
        return loaded != null
            && loaded.RecentAiSamples() == 13
            && Mathf.Abs(loaded.aiHighRatio - 4.0f / 13.0f) < 0.001f
            && Mathf.Abs(loaded.aiFlatRatio - 7.0f / 13.0f) < 0.001f
            && Mathf.Abs(loaded.aiSmashRatio - 2.0f / 13.0f) < 0.001f;
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static string NormalizePath(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            return "";
        }

        return Path.GetFullPath(path.Trim().Trim('"'));
    }

    private static string Normalize(string value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return "";
        }

        return value.Trim().TrimStart('-', '/').ToLowerInvariant();
    }
}
