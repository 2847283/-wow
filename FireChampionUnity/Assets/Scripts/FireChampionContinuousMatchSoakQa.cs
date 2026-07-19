using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class FireChampionContinuousMatchSoakQaConfig
{
    public string reportPath = "";
    public float durationSeconds = 600.0f;
    public int minimumMatches = 12;
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(reportPath); }
    }
}

public struct FireChampionSoakFixture
{
    public int index;
    public int leftRole;
    public int rightRole;
    public int court;
}

public struct FireChampionProfileFileSetFingerprint
{
    public FireChampionFileFingerprint primary;
    public FireChampionFileFingerprint backup;
    public FireChampionFileFingerprint temporary;
}

public struct FireChampionContinuousMatchSoakSample
{
    public ScreenState screen;
    public GameMode mode;
    public int fixtureIndex;
    public int leftRole;
    public int rightRole;
    public int court;
    public int leftScore;
    public int rightScore;
    public int leftGames;
    public int rightGames;
    public int rallyHits;
    public int longestRally;
    public int errors;
    public int skillsUsed;
    public int serveFaults;
    public bool waitingForServe;
    public bool matchOver;
    public bool paused;
    public bool qaAutoPlay;
    public bool profileSaveSuppressed;
    public bool runtimeReady;
    public float courtHalfWidth;
    public float groundY;
    public float shuttleX;
    public float shuttleY;
    public float shuttleVx;
    public float shuttleVy;
    public float leftX;
    public float leftY;
    public float rightX;
    public float rightY;
    public long allocatedMemoryBytes;

    public int TotalScore
    {
        get { return leftScore + rightScore + (leftGames + rightGames) * 100; }
    }

    public bool Finite
    {
        get
        {
            return IsFinite(courtHalfWidth)
                && IsFinite(groundY)
                && IsFinite(shuttleX)
                && IsFinite(shuttleY)
                && IsFinite(shuttleVx)
                && IsFinite(shuttleVy)
                && IsFinite(leftX)
                && IsFinite(leftY)
                && IsFinite(rightX)
                && IsFinite(rightY);
        }
    }

    public bool PhysicsWithinBounds
    {
        get
        {
            float halfWidth = Mathf.Max(1.0f, courtHalfWidth);
            return Finite
                && Mathf.Abs(leftX) <= halfWidth + 1.0f
                && Mathf.Abs(rightX) <= halfWidth + 1.0f
                && leftY >= groundY - 0.25f && leftY <= groundY + 20.0f
                && rightY >= groundY - 0.25f && rightY <= groundY + 20.0f
                && Mathf.Abs(shuttleX) <= halfWidth + 4.0f
                && shuttleY >= groundY - 4.0f && shuttleY <= groundY + 30.0f;
        }
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }
}

public enum FireChampionContinuousMatchSoakAction
{
    None,
    StartNextMatch,
    Finish
}

public sealed class FireChampionSoakMatchRecord
{
    public int fixtureIndex;
    public int leftRole;
    public int rightRole;
    public int court;
    public int leftScore;
    public int rightScore;
    public int leftGames;
    public int rightGames;
    public int longestRally;
    public int errors;
    public int skillsUsed;
    public int serveFaults;
    public float elapsedSeconds;
}

public static class FireChampionContinuousMatchSoakQa
{
    public const string ReportArgumentName = "-firechampion-qa-soak-report";
    public const string DurationArgumentName = "-firechampion-qa-soak-duration";
    public const string MinimumMatchesArgumentName = "-firechampion-qa-soak-min-matches";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-soak";

    public static FireChampionContinuousMatchSoakQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionContinuousMatchSoakQaConfig Parse(string[] args)
    {
        FireChampionContinuousMatchSoakQaConfig config = new FireChampionContinuousMatchSoakQaConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampionqasoakreport" || current == "firechampion-qa-soak-report")
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-soak-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.reportPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampionqasoakduration" || current == "firechampion-qa-soak-duration")
            {
                if (i + 1 < args.Length)
                {
                    config.durationSeconds = ParseDuration(args[i + 1], config.durationSeconds);
                }
                continue;
            }

            const string durationPrefix = "firechampion-qa-soak-duration=";
            if (current.StartsWith(durationPrefix, StringComparison.Ordinal))
            {
                config.durationSeconds = ParseDuration(raw.Substring(raw.IndexOf('=') + 1), config.durationSeconds);
                continue;
            }

            if (current == "firechampionqasoakminmatches" || current == "firechampion-qa-soak-min-matches")
            {
                if (i + 1 < args.Length)
                {
                    config.minimumMatches = ParseMinimumMatches(args[i + 1], config.minimumMatches);
                }
                continue;
            }

            const string minimumPrefix = "firechampion-qa-soak-min-matches=";
            if (current.StartsWith(minimumPrefix, StringComparison.Ordinal))
            {
                config.minimumMatches = ParseMinimumMatches(raw.Substring(raw.IndexOf('=') + 1), config.minimumMatches);
                continue;
            }

            if (current == "firechampionqaexitaftersoak" || current == "firechampion-qa-exit-after-soak")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static FireChampionSoakFixture Fixture(int index, int roleCount, int courtCount)
    {
        int safeIndex = Mathf.Max(0, index);
        int safeRoles = Mathf.Clamp(roleCount, 1, 30);
        int safeCourts = Mathf.Clamp(courtCount, 1, 30);
        FireChampionSoakFixture fixture = new FireChampionSoakFixture();
        fixture.index = safeIndex;
        fixture.leftRole = safeIndex % safeRoles;
        fixture.rightRole = (safeIndex + 1 + safeIndex / safeRoles) % safeRoles;
        fixture.court = safeIndex % safeCourts;
        return fixture;
    }

    public static FireChampionProfileFileSetFingerprint CaptureProfileFileSet(string primaryPath)
    {
        FireChampionProfileFileSetFingerprint files = new FireChampionProfileFileSetFingerprint();
        files.primary = FireChampionLocalPvpFlowQa.CaptureFile(primaryPath);
        files.backup = FireChampionLocalPvpFlowQa.CaptureFile(primaryPath + FireChampionAtomicFileStore.BackupSuffix);
        files.temporary = FireChampionLocalPvpFlowQa.CaptureFile(primaryPath + FireChampionAtomicFileStore.TemporarySuffix);
        return files;
    }

    public static bool ProfileFileSetMatches(string primaryPath, FireChampionProfileFileSetFingerprint expected)
    {
        return FireChampionLocalPvpFlowQa.FileMatches(primaryPath, expected.primary)
            && FireChampionLocalPvpFlowQa.FileMatches(primaryPath + FireChampionAtomicFileStore.BackupSuffix, expected.backup)
            && FireChampionLocalPvpFlowQa.FileMatches(primaryPath + FireChampionAtomicFileStore.TemporarySuffix, expected.temporary);
    }

    public static IEnumerator RunAndMaybeQuit(
        FireChampionContinuousMatchSoakQaConfig config,
        int roleCount,
        int courtCount,
        Func<FireChampionContinuousMatchSoakSample> sampleProvider,
        Action<int> startFixture,
        Action<FireChampionContinuousMatchSoakQaResult> finalizeIsolation)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        FireChampionContinuousMatchSoakQaResult result = CreateResult(config, roleCount, courtCount);
        bool canRun = sampleProvider != null && startFixture != null;
        if (!canRun)
        {
            result.AddExternalFailure("missing-callback");
        }
        else
        {
            try
            {
                startFixture(0);
                if (result.Observe(sampleProvider(), 0.0f) == FireChampionContinuousMatchSoakAction.Finish)
                {
                    canRun = false;
                }
            }
            catch (Exception ex)
            {
                canRun = false;
                result.AddExternalFailure("start-exception:" + ex.GetType().Name);
                Debug.LogException(ex);
            }
        }

        if (canRun)
        {
            yield return null;
            while (true)
            {
                yield return null;
                FireChampionContinuousMatchSoakAction action;
                try
                {
                    action = result.Observe(
                        sampleProvider(),
                        Mathf.Max(0.0f, Time.unscaledDeltaTime));
                }
                catch (Exception ex)
                {
                    result.AddExternalFailure("sample-exception:" + ex.GetType().Name);
                    Debug.LogException(ex);
                    break;
                }

                if (action == FireChampionContinuousMatchSoakAction.StartNextMatch)
                {
                    try
                    {
                        startFixture(result.ExpectedFixtureIndex);
                        if (result.Observe(sampleProvider(), 0.0f) == FireChampionContinuousMatchSoakAction.Finish)
                        {
                            break;
                        }
                    }
                    catch (Exception ex)
                    {
                        result.AddExternalFailure("restart-exception:" + ex.GetType().Name);
                        Debug.LogException(ex);
                        break;
                    }
                }
                else if (action == FireChampionContinuousMatchSoakAction.Finish)
                {
                    break;
                }
            }
        }

        try
        {
            if (finalizeIsolation != null)
            {
                finalizeIsolation(result);
            }
            else
            {
                result.AddExternalFailure("missing-isolation-finalizer");
            }
        }
        catch (Exception ex)
        {
            result.AddExternalFailure("isolation-exception:" + ex.GetType().Name);
            Debug.LogException(ex);
        }

        result.FinalizeAssessment();
        string reportFailure;
        if (!TryWriteReport(config.reportPath, result, out reportFailure))
        {
            result.AddExternalFailure("report-write");
            result.FinalizeAssessment();
            Debug.LogError("Fire Champion continuous match soak QA report write failed: " + reportFailure);
        }

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static FireChampionContinuousMatchSoakQaResult AnalyzeSamples(
        FireChampionContinuousMatchSoakQaConfig config,
        int roleCount,
        int courtCount,
        FireChampionContinuousMatchSoakSample[] samples,
        float secondsPerSample,
        bool profileSaveSuppressed,
        bool profileFileUnchanged,
        bool inMemoryProfileRestored)
    {
        FireChampionContinuousMatchSoakQaResult result = CreateResult(config, roleCount, courtCount);
        if (samples != null)
        {
            for (int i = 0; i < samples.Length; i++)
            {
                FireChampionContinuousMatchSoakAction action = result.Observe(samples[i], secondsPerSample);
                if (action == FireChampionContinuousMatchSoakAction.Finish)
                {
                    break;
                }
            }
        }

        result.SetProfileIsolation(profileSaveSuppressed, profileFileUnchanged, inMemoryProfileRestored);
        result.FinalizeAssessment();
        return result;
    }

    public static string ReportText(FireChampionContinuousMatchSoakQaResult result)
    {
        FireChampionContinuousMatchSoakQaResult safe = result ?? new FireChampionContinuousMatchSoakQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Continuous Match Soak QA");
        Append(builder, "passed", safe.Passed);
        Append(builder, "durationReached", safe.durationReached);
        Append(builder, "minimumMatchesReached", safe.minimumMatchesReached);
        Append(builder, "fullRoleCoverage", safe.fullRoleCoverage);
        Append(builder, "fullCourtCoverage", safe.fullCourtCoverage);
        Append(builder, "finiteState", safe.finiteState);
        Append(builder, "physicsWithinBounds", safe.physicsWithinBounds);
        Append(builder, "resetIntegrity", safe.resetIntegrity);
        Append(builder, "transitionIntegrity", safe.transitionIntegrity);
        Append(builder, "matchDurationWithinLimit", safe.matchDurationWithinLimit);
        Append(builder, "noLongStall", safe.noLongStall);
        Append(builder, "memorySamplingAvailable", safe.memorySamplingAvailable);
        Append(builder, "memoryWithinBudget", safe.memoryWithinBudget);
        Append(builder, "profileSaveSuppressed", safe.profileSaveSuppressed);
        Append(builder, "profileFileUnchanged", safe.profileFileUnchanged);
        Append(builder, "inMemoryProfileRestored", safe.inMemoryProfileRestored);
        Append(builder, "targetDurationSeconds", safe.targetDurationSeconds);
        Append(builder, "measuredDurationSeconds", safe.measuredDurationSeconds);
        Append(builder, "minimumMatches", safe.minimumMatches);
        Append(builder, "completedMatches", safe.completedMatches);
        Append(builder, "restartRequests", safe.restartRequests);
        Append(builder, "confirmedRestarts", safe.confirmedRestarts);
        Append(builder, "frameCount", safe.frameCount);
        Append(builder, "activityEvents", safe.activityEvents);
        Append(builder, "scoreEvents", safe.scoreEvents);
        Append(builder, "leftRoleMask", safe.leftRoleMask);
        Append(builder, "rightRoleMask", safe.rightRoleMask);
        Append(builder, "courtMask", safe.courtMask);
        Append(builder, "maxLongestRally", safe.maxLongestRally);
        Append(builder, "maxActiveStallSeconds", safe.maxActiveStallSeconds);
        Append(builder, "maxSummaryTransitionSeconds", safe.maxSummaryTransitionSeconds);
        Append(builder, "baselineAllocatedMemoryBytes", safe.baselineAllocatedMemoryBytes);
        Append(builder, "finalAllocatedMemoryBytes", safe.finalAllocatedMemoryBytes);
        Append(builder, "peakAllocatedMemoryBytes", safe.peakAllocatedMemoryBytes);
        Append(builder, "allocatedMemoryGrowthBytes", safe.allocatedMemoryGrowthBytes);
        builder.AppendLine("failure=" + safe.failure);
        for (int i = 0; i < safe.matches.Count; i++)
        {
            FireChampionSoakMatchRecord match = safe.matches[i];
            builder.Append("match[").Append(i).Append("]=fixture:").Append(match.fixtureIndex)
                .Append(",leftRole:").Append(match.leftRole)
                .Append(",rightRole:").Append(match.rightRole)
                .Append(",court:").Append(match.court)
                .Append(",score:").Append(match.leftScore).Append(':').Append(match.rightScore)
                .Append(",games:").Append(match.leftGames).Append(':').Append(match.rightGames)
                .Append(",longestRally:").Append(match.longestRally)
                .Append(",errors:").Append(match.errors)
                .Append(",skills:").Append(match.skillsUsed)
                .Append(",serveFaults:").Append(match.serveFaults)
                .Append(",seconds:").Append(match.elapsedSeconds.ToString("0.###", CultureInfo.InvariantCulture))
                .AppendLine();
        }
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    public static float ClampDuration(float durationSeconds)
    {
        return Mathf.Clamp(durationSeconds, 5.0f, 86400.0f);
    }

    public static bool TryWriteReport(string reportPath, FireChampionContinuousMatchSoakQaResult result, out string failure)
    {
        failure = "";
        try
        {
            string directory = Path.GetDirectoryName(reportPath);
            if (!string.IsNullOrEmpty(directory))
            {
                Directory.CreateDirectory(directory);
            }
            File.WriteAllText(reportPath, ReportText(result), Encoding.UTF8);
            Debug.Log("Fire Champion continuous match soak QA report written: " + reportPath);
            return true;
        }
        catch (Exception ex)
        {
            failure = ex.GetType().Name + ":" + ex.Message;
            return false;
        }
    }

    private static FireChampionContinuousMatchSoakQaResult CreateResult(FireChampionContinuousMatchSoakQaConfig config, int roleCount, int courtCount)
    {
        FireChampionContinuousMatchSoakQaConfig safe = config ?? new FireChampionContinuousMatchSoakQaConfig();
        FireChampionContinuousMatchSoakQaResult result = new FireChampionContinuousMatchSoakQaResult();
        result.Configure(safe.durationSeconds, safe.minimumMatches, roleCount, courtCount);
        return result;
    }

    private static float ParseDuration(string value, float fallback)
    {
        float parsed;
        return float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out parsed)
            ? ClampDuration(parsed)
            : fallback;
    }

    private static int ParseMinimumMatches(string value, int fallback)
    {
        int parsed;
        return int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out parsed)
            ? Mathf.Clamp(parsed, 1, 10000)
            : fallback;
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
        return (value ?? "").Trim().TrimStart('-', '/').ToLowerInvariant();
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }

    private static void Append(StringBuilder builder, string key, long value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }

    private static void Append(StringBuilder builder, string key, float value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString("0.###", CultureInfo.InvariantCulture));
    }
}
