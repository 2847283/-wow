using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class FireChampionAutoMatchStabilityQaConfig
{
    public string reportPath = "";
    public float durationSeconds = 60.0f;
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(reportPath); }
    }
}

public struct FireChampionAutoMatchStabilitySample
{
    public ScreenState screen;
    public GameMode mode;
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
    public float shuttleX;
    public float shuttleY;
    public float shuttleVx;
    public float shuttleVy;
    public float leftX;
    public float leftY;
    public float rightX;
    public float rightY;

    public int TotalScore
    {
        get { return leftScore + rightScore + (leftGames + rightGames) * 100; }
    }

    public bool Finished
    {
        get { return matchOver || screen == ScreenState.Summary; }
    }

    public bool Finite
    {
        get
        {
            return IsFinite(shuttleX)
                && IsFinite(shuttleY)
                && IsFinite(shuttleVx)
                && IsFinite(shuttleVy)
                && IsFinite(leftX)
                && IsFinite(leftY)
                && IsFinite(rightX)
                && IsFinite(rightY);
        }
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }
}

public sealed class FireChampionAutoMatchStabilityQaResult
{
    private const float MinimumFrameRateForQa = 15.0f;
    private const float MaximumActiveStallSeconds = 12.0f;

    private bool hasLastSample;
    private FireChampionAutoMatchStabilitySample lastSample;
    private float secondsSinceActivity;

    public float targetDurationSeconds;
    public float measuredDurationSeconds;
    public int frameCount;
    public int activityEvents;
    public int scoreEvents;
    public int startTotalScore;
    public int finalTotalScore;
    public int finalLeftScore;
    public int finalRightScore;
    public int finalLeftGames;
    public int finalRightGames;
    public int maxLongestRally;
    public int finalErrors;
    public int finalSkillsUsed;
    public int finalServeFaults;
    public float maxSecondsWithoutActivity;
    public bool durationReached;
    public bool enoughFrames;
    public bool finiteState = true;
    public bool autoPlaySeen;
    public bool matchStarted;
    public bool progressed;
    public bool noLongStall;
    public bool finalMatchOver;
    public bool finalWaitingForServe;
    public bool finalPaused;
    public ScreenState finalScreen;
    public GameMode finalMode;
    public string failure = "";

    public bool Passed
    {
        get
        {
            return durationReached
                && enoughFrames
                && finiteState
                && autoPlaySeen
                && matchStarted
                && progressed
                && noLongStall
                && string.IsNullOrEmpty(failure);
        }
    }

    public void Observe(FireChampionAutoMatchStabilitySample sample, float deltaSeconds)
    {
        float safeDelta = Mathf.Max(0.0f, deltaSeconds);
        measuredDurationSeconds += safeDelta;
        frameCount++;
        finiteState = finiteState && sample.Finite;
        autoPlaySeen = autoPlaySeen || sample.qaAutoPlay;
        matchStarted = matchStarted || sample.screen == ScreenState.Playing || sample.screen == ScreenState.Summary;
        maxLongestRally = Mathf.Max(maxLongestRally, sample.longestRally);
        finalTotalScore = sample.TotalScore;
        finalLeftScore = sample.leftScore;
        finalRightScore = sample.rightScore;
        finalLeftGames = sample.leftGames;
        finalRightGames = sample.rightGames;
        finalErrors = sample.errors;
        finalSkillsUsed = sample.skillsUsed;
        finalServeFaults = sample.serveFaults;
        finalMatchOver = sample.matchOver;
        finalWaitingForServe = sample.waitingForServe;
        finalPaused = sample.paused;
        finalScreen = sample.screen;
        finalMode = sample.mode;

        if (!hasLastSample)
        {
            startTotalScore = sample.TotalScore;
            hasLastSample = true;
            lastSample = sample;
            return;
        }

        bool scoreChanged = sample.TotalScore != lastSample.TotalScore;
        bool activity = scoreChanged
            || sample.rallyHits != lastSample.rallyHits
            || sample.longestRally != lastSample.longestRally
            || sample.waitingForServe != lastSample.waitingForServe
            || sample.matchOver != lastSample.matchOver
            || Moved(sample, lastSample);

        if (scoreChanged)
        {
            scoreEvents++;
        }

        if (activity)
        {
            activityEvents++;
            secondsSinceActivity = 0.0f;
        }
        else if (!sample.Finished)
        {
            secondsSinceActivity += safeDelta;
            maxSecondsWithoutActivity = Mathf.Max(maxSecondsWithoutActivity, secondsSinceActivity);
        }

        lastSample = sample;
    }

    public void FinalizeAssessment()
    {
        durationReached = measuredDurationSeconds >= targetDurationSeconds * 0.98f;
        enoughFrames = frameCount >= Mathf.CeilToInt(targetDurationSeconds * MinimumFrameRateForQa);
        progressed = scoreEvents > 0 || finalTotalScore > startTotalScore || finalMatchOver;
        noLongStall = finalMatchOver || maxSecondsWithoutActivity <= MaximumActiveStallSeconds;
        failure = BuildFailureText();
    }

    private string BuildFailureText()
    {
        StringBuilder builder = new StringBuilder();
        AppendFailure(builder, durationReached, "duration");
        AppendFailure(builder, enoughFrames, "frame-count");
        AppendFailure(builder, finiteState, "finite-state");
        AppendFailure(builder, autoPlaySeen, "autoplay");
        AppendFailure(builder, matchStarted, "match-start");
        AppendFailure(builder, progressed, "progress");
        AppendFailure(builder, noLongStall, "stall");
        return builder.ToString();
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

    private static bool Moved(FireChampionAutoMatchStabilitySample current, FireChampionAutoMatchStabilitySample previous)
    {
        float shuttleDelta = Mathf.Abs(current.shuttleX - previous.shuttleX) + Mathf.Abs(current.shuttleY - previous.shuttleY);
        float leftDelta = Mathf.Abs(current.leftX - previous.leftX) + Mathf.Abs(current.leftY - previous.leftY);
        float rightDelta = Mathf.Abs(current.rightX - previous.rightX) + Mathf.Abs(current.rightY - previous.rightY);
        return shuttleDelta > 0.02f || leftDelta > 0.02f || rightDelta > 0.02f;
    }
}

public static class FireChampionAutoMatchStabilityQa
{
    public const string ReportArgumentName = "-firechampion-qa-stability-report";
    public const string DurationArgumentName = "-firechampion-qa-stability-duration";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-stability";

    public static FireChampionAutoMatchStabilityQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionAutoMatchStabilityQaConfig Parse(string[] args)
    {
        FireChampionAutoMatchStabilityQaConfig config = new FireChampionAutoMatchStabilityQaConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampionqastabilityreport" || current == "firechampion-qa-stability-report")
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-stability-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.reportPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampionqastabilityduration" || current == "firechampion-qa-stability-duration")
            {
                if (i + 1 < args.Length)
                {
                    config.durationSeconds = ParseDuration(args[i + 1], config.durationSeconds);
                }
                continue;
            }

            const string durationPrefix = "firechampion-qa-stability-duration=";
            if (current.StartsWith(durationPrefix, StringComparison.Ordinal))
            {
                config.durationSeconds = ParseDuration(raw.Substring(raw.IndexOf('=') + 1), config.durationSeconds);
                continue;
            }

            if (current == "firechampionqaexitafterstability" || current == "firechampion-qa-exit-after-stability")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static IEnumerator RunAndMaybeQuit(FireChampionAutoMatchStabilityQaConfig config, Func<FireChampionAutoMatchStabilitySample> sampleProvider)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        string reportPath = config.reportPath;
        string directory = Path.GetDirectoryName(reportPath);
        if (!string.IsNullOrEmpty(directory))
        {
            Directory.CreateDirectory(directory);
        }

        FireChampionAutoMatchStabilityQaResult result = new FireChampionAutoMatchStabilityQaResult();
        result.targetDurationSeconds = ParseDuration(config.durationSeconds.ToString(CultureInfo.InvariantCulture), 60.0f);

        yield return null;
        while (result.measuredDurationSeconds < result.targetDurationSeconds)
        {
            yield return null;
            float deltaTime = Mathf.Max(Time.unscaledDeltaTime, 0.0f);
            if (sampleProvider == null)
            {
                break;
            }

            result.Observe(sampleProvider(), deltaTime);
        }

        result.FinalizeAssessment();
        File.WriteAllText(reportPath, ReportText(result), Encoding.UTF8);
        Debug.Log("Fire Champion auto-match stability QA report written: " + reportPath);

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static FireChampionAutoMatchStabilityQaResult AnalyzeSamples(float targetDurationSeconds, FireChampionAutoMatchStabilitySample[] samples, float secondsPerSample)
    {
        FireChampionAutoMatchStabilityQaResult result = new FireChampionAutoMatchStabilityQaResult();
        result.targetDurationSeconds = ParseDuration(targetDurationSeconds.ToString(CultureInfo.InvariantCulture), 60.0f);
        if (samples != null)
        {
            for (int i = 0; i < samples.Length; i++)
            {
                result.Observe(samples[i], secondsPerSample);
            }
        }

        result.FinalizeAssessment();
        return result;
    }

    public static string ReportText(FireChampionAutoMatchStabilityQaResult result)
    {
        FireChampionAutoMatchStabilityQaResult safe = result ?? new FireChampionAutoMatchStabilityQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Auto Match Stability QA");
        Append(builder, "passed", safe.Passed);
        Append(builder, "durationReached", safe.durationReached);
        Append(builder, "enoughFrames", safe.enoughFrames);
        Append(builder, "finiteState", safe.finiteState);
        Append(builder, "autoPlaySeen", safe.autoPlaySeen);
        Append(builder, "matchStarted", safe.matchStarted);
        Append(builder, "progressed", safe.progressed);
        Append(builder, "noLongStall", safe.noLongStall);
        Append(builder, "targetDurationSeconds", safe.targetDurationSeconds);
        Append(builder, "measuredDurationSeconds", safe.measuredDurationSeconds);
        Append(builder, "frameCount", safe.frameCount);
        Append(builder, "activityEvents", safe.activityEvents);
        Append(builder, "scoreEvents", safe.scoreEvents);
        Append(builder, "startTotalScore", safe.startTotalScore);
        Append(builder, "finalTotalScore", safe.finalTotalScore);
        Append(builder, "finalLeftScore", safe.finalLeftScore);
        Append(builder, "finalRightScore", safe.finalRightScore);
        Append(builder, "finalLeftGames", safe.finalLeftGames);
        Append(builder, "finalRightGames", safe.finalRightGames);
        Append(builder, "maxLongestRally", safe.maxLongestRally);
        Append(builder, "finalErrors", safe.finalErrors);
        Append(builder, "finalSkillsUsed", safe.finalSkillsUsed);
        Append(builder, "finalServeFaults", safe.finalServeFaults);
        Append(builder, "maxSecondsWithoutActivity", safe.maxSecondsWithoutActivity);
        Append(builder, "finalMatchOver", safe.finalMatchOver);
        Append(builder, "finalWaitingForServe", safe.finalWaitingForServe);
        Append(builder, "finalPaused", safe.finalPaused);
        builder.AppendLine("finalScreen=" + safe.finalScreen);
        builder.AppendLine("finalMode=" + safe.finalMode);
        builder.AppendLine("failure=" + safe.failure);
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }

    private static void Append(StringBuilder builder, string key, float value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString("0.###", CultureInfo.InvariantCulture));
    }

    private static string NormalizePath(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            return "";
        }

        return Path.GetFullPath(path.Trim().Trim('"'));
    }

    private static float ParseDuration(string value, float fallback)
    {
        float parsed;
        if (float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out parsed))
        {
            return Mathf.Clamp(parsed, 5.0f, 600.0f);
        }

        return fallback;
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
