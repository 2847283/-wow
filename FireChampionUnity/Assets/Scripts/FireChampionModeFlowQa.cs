using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public enum FireChampionModeFlowScope
{
    All,
    Tutorial,
    Practice,
    Tournament
}

public sealed class FireChampionModeFlowQaConfig
{
    public string reportPath = "";
    public FireChampionModeFlowScope scope = FireChampionModeFlowScope.All;
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(reportPath); }
    }
}

public sealed class FireChampionModeFlowQaResult
{
    public FireChampionModeFlowScope scope;
    public bool tutorialModeStarted;
    public bool tutorialMoveJump;
    public bool tutorialServe;
    public bool tutorialFlatHit;
    public bool tutorialSmash;
    public bool tutorialSkill;
    public bool tutorialCompleted;
    public bool practiceModeStarted;
    public bool practiceContact;
    public bool practiceTargetHit;
    public bool practiceTargetMiss;
    public bool practiceTimelineRecorded;
    public bool practiceProfileCommitted;
    public bool practiceReturnedToMenu;
    public bool tournamentStarted;
    public bool tournamentOpponentsCorrect;
    public int tournamentRoundsCompleted;
    public int tournamentTransitions;
    public int tournamentMedalsEarned;
    public int tournamentWinsEarned;
    public bool tournamentChampionRecorded;
    public bool tournamentRunCleared;
    public bool tournamentReturnedToMenu;
    public bool profileSaveSuppressed;
    public bool profileFilesUnchanged;
    public bool profileMemoryRestored;
    public bool finiteState;
    public bool finalMainMenu;
    public string profilePath = "";
    public string failure = "";

    public bool Passed
    {
        get
        {
            return TutorialPassed
                && PracticePassed
                && TournamentPassed
                && profileSaveSuppressed
                && profileFilesUnchanged
                && profileMemoryRestored
                && finiteState
                && finalMainMenu
                && string.IsNullOrEmpty(failure);
        }
    }

    private bool TutorialPassed
    {
        get
        {
            return !Includes(FireChampionModeFlowScope.Tutorial)
                || (tutorialModeStarted && tutorialMoveJump && tutorialServe && tutorialFlatHit
                    && tutorialSmash && tutorialSkill && tutorialCompleted);
        }
    }

    private bool PracticePassed
    {
        get
        {
            return !Includes(FireChampionModeFlowScope.Practice)
                || (practiceModeStarted && practiceContact && practiceTargetHit && practiceTargetMiss
                    && practiceTimelineRecorded && practiceProfileCommitted && practiceReturnedToMenu);
        }
    }

    private bool TournamentPassed
    {
        get
        {
            return !Includes(FireChampionModeFlowScope.Tournament)
                || (tournamentStarted && tournamentOpponentsCorrect
                    && tournamentRoundsCompleted == TournamentProgression.RoundCount
                    && tournamentTransitions == TournamentProgression.RoundCount - 1
                    && tournamentMedalsEarned == ExpectedTournamentMedals()
                    && tournamentWinsEarned == TournamentProgression.RoundCount
                    && tournamentChampionRecorded && tournamentRunCleared && tournamentReturnedToMenu);
        }
    }

    public bool Includes(FireChampionModeFlowScope requested)
    {
        return scope == FireChampionModeFlowScope.All || scope == requested;
    }

    public void FinalizeAssessment()
    {
        StringBuilder builder = new StringBuilder(failure ?? "");
        AppendFailure(builder, TutorialPassed, "tutorial");
        AppendFailure(builder, PracticePassed, "practice");
        AppendFailure(builder, TournamentPassed, "tournament");
        AppendFailure(builder, profileSaveSuppressed, "save-suppression");
        AppendFailure(builder, profileFilesUnchanged, "profile-files");
        AppendFailure(builder, profileMemoryRestored, "profile-memory");
        AppendFailure(builder, finiteState, "finite-state");
        AppendFailure(builder, finalMainMenu, "final-menu");
        failure = builder.ToString();
    }

    public static int ExpectedTournamentMedals()
    {
        int total = 0;
        for (int i = 0; i < TournamentProgression.RoundCount; i++)
        {
            total += TournamentProgression.RewardMedalsForRound(i);
        }

        return total;
    }

    private static void AppendFailure(StringBuilder builder, bool condition, string label)
    {
        if (condition)
        {
            return;
        }

        if (builder.Length > 0)
        {
            builder.Append(',');
        }

        builder.Append(label);
    }
}

public static class FireChampionModeFlowQa
{
    public const string ReportArgumentName = "-firechampion-qa-mode-flow-report";
    public const string ScopeArgumentName = "-firechampion-qa-mode-flow";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-mode-flow";

    public static FireChampionModeFlowQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionModeFlowQaConfig Parse(string[] args)
    {
        FireChampionModeFlowQaConfig config = new FireChampionModeFlowQaConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampion-qa-mode-flow-report")
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-mode-flow-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.reportPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampion-qa-mode-flow")
            {
                config.scope = i + 1 < args.Length ? ParseScope(args[i + 1]) : FireChampionModeFlowScope.All;
                continue;
            }

            const string scopePrefix = "firechampion-qa-mode-flow=";
            if (current.StartsWith(scopePrefix, StringComparison.Ordinal))
            {
                config.scope = ParseScope(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampion-qa-exit-after-mode-flow")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static IEnumerator WriteReportAndMaybeQuit(FireChampionModeFlowQaConfig config, FireChampionModeFlowQaResult result)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        FireChampionModeFlowQaResult safe = result ?? new FireChampionModeFlowQaResult { scope = config.scope };
        safe.FinalizeAssessment();
        if (FireChampionQaReportWriter.TryWriteAllText("mode flow", config.reportPath, ReportText(safe)))
        {
            Debug.Log("Fire Champion mode flow QA report written: " + config.reportPath + " (passed=" + safe.Passed + ")");
        }

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static string ReportText(FireChampionModeFlowQaResult result)
    {
        FireChampionModeFlowQaResult safe = result ?? new FireChampionModeFlowQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Mode Flow QA");
        Append(builder, "passed", safe.Passed);
        builder.AppendLine("scope=" + safe.scope);
        Append(builder, "tutorialModeStarted", safe.tutorialModeStarted);
        Append(builder, "tutorialMoveJump", safe.tutorialMoveJump);
        Append(builder, "tutorialServe", safe.tutorialServe);
        Append(builder, "tutorialFlatHit", safe.tutorialFlatHit);
        Append(builder, "tutorialSmash", safe.tutorialSmash);
        Append(builder, "tutorialSkill", safe.tutorialSkill);
        Append(builder, "tutorialCompleted", safe.tutorialCompleted);
        Append(builder, "practiceModeStarted", safe.practiceModeStarted);
        Append(builder, "practiceContact", safe.practiceContact);
        Append(builder, "practiceTargetHit", safe.practiceTargetHit);
        Append(builder, "practiceTargetMiss", safe.practiceTargetMiss);
        Append(builder, "practiceTimelineRecorded", safe.practiceTimelineRecorded);
        Append(builder, "practiceProfileCommitted", safe.practiceProfileCommitted);
        Append(builder, "practiceReturnedToMenu", safe.practiceReturnedToMenu);
        Append(builder, "tournamentStarted", safe.tournamentStarted);
        Append(builder, "tournamentOpponentsCorrect", safe.tournamentOpponentsCorrect);
        Append(builder, "tournamentRoundsCompleted", safe.tournamentRoundsCompleted);
        Append(builder, "tournamentTransitions", safe.tournamentTransitions);
        Append(builder, "tournamentMedalsEarned", safe.tournamentMedalsEarned);
        Append(builder, "tournamentWinsEarned", safe.tournamentWinsEarned);
        Append(builder, "tournamentChampionRecorded", safe.tournamentChampionRecorded);
        Append(builder, "tournamentRunCleared", safe.tournamentRunCleared);
        Append(builder, "tournamentReturnedToMenu", safe.tournamentReturnedToMenu);
        Append(builder, "profileSaveSuppressed", safe.profileSaveSuppressed);
        Append(builder, "profileFilesUnchanged", safe.profileFilesUnchanged);
        Append(builder, "profileMemoryRestored", safe.profileMemoryRestored);
        Append(builder, "finiteState", safe.finiteState);
        Append(builder, "finalMainMenu", safe.finalMainMenu);
        builder.AppendLine("profilePath=" + safe.profilePath);
        builder.AppendLine("failure=" + safe.failure);
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    private static FireChampionModeFlowScope ParseScope(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "tutorial") return FireChampionModeFlowScope.Tutorial;
        if (normalized == "practice") return FireChampionModeFlowScope.Practice;
        if (normalized == "tournament") return FireChampionModeFlowScope.Tournament;
        return FireChampionModeFlowScope.All;
    }

    private static string Normalize(string value)
    {
        return (value ?? "").Trim().TrimStart('-', '/').ToLowerInvariant();
    }

    private static string NormalizePath(string path)
    {
        string trimmed = (path ?? "").Trim().Trim('"');
        return string.IsNullOrEmpty(trimmed) ? "" : Path.GetFullPath(trimmed);
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }
}
