using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class FireChampionQaPerformanceConfig
{
    public string outputPath = "";
    public float durationSeconds = 30.0f;
    public float warmupSeconds = 2.0f;
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(outputPath); }
    }
}

public static class FireChampionQaPerformance
{
    public const string ReportArgumentName = "-firechampion-qa-perf-report";
    public const string DurationArgumentName = "-firechampion-qa-perf-duration";
    public const string WarmupArgumentName = "-firechampion-qa-perf-warmup";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-perf";

    public static FireChampionQaPerformanceConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaPerformanceConfig Parse(string[] args)
    {
        FireChampionQaPerformanceConfig config = new FireChampionQaPerformanceConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampionqaperfreport" || current == "firechampion-qa-perf-report")
            {
                config.outputPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-perf-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.outputPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampionqaperfduration" || current == "firechampion-qa-perf-duration")
            {
                if (i + 1 < args.Length)
                {
                    config.durationSeconds = ParseDuration(args[i + 1], config.durationSeconds);
                }
                continue;
            }

            const string durationPrefix = "firechampion-qa-perf-duration=";
            if (current.StartsWith(durationPrefix, StringComparison.Ordinal))
            {
                config.durationSeconds = ParseDuration(raw.Substring(raw.IndexOf('=') + 1), config.durationSeconds);
                continue;
            }

            if (current == "firechampionqaperfwarmup" || current == "firechampion-qa-perf-warmup")
            {
                if (i + 1 < args.Length)
                {
                    config.warmupSeconds = ParseWarmup(args[i + 1], config.warmupSeconds);
                }
                continue;
            }

            const string warmupPrefix = "firechampion-qa-perf-warmup=";
            if (current.StartsWith(warmupPrefix, StringComparison.Ordinal))
            {
                config.warmupSeconds = ParseWarmup(raw.Substring(raw.IndexOf('=') + 1), config.warmupSeconds);
                continue;
            }

            if (current == "firechampionqaexitafterperf" || current == "firechampion-qa-exit-after-perf")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static IEnumerator RunAndMaybeQuit(FireChampionQaPerformanceConfig config)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        string outputPath = config.outputPath;
        float targetDuration = Mathf.Clamp(config.durationSeconds, 1.0f, 600.0f);
        float targetWarmup = Mathf.Clamp(config.warmupSeconds, 0.0f, 30.0f);
        double warmupElapsed = 0.0;
        yield return null;
        while (warmupElapsed < targetWarmup)
        {
            yield return null;
            warmupElapsed += Math.Max(0.0f, Time.unscaledDeltaTime);
        }

        FireChampionFrameTimeMetrics metrics = new FireChampionFrameTimeMetrics();
        FireChampionProfilerRecorderSet profilerRecorders = new FireChampionProfilerRecorderSet();
        double allocatedMemoryStartMb = ToMegabytes(Profiler.GetTotalAllocatedMemoryLong());
        double gcMemoryStartMb = ToMegabytes(GC.GetTotalMemory(false));
        double measuredDuration = 0.0;
        while (measuredDuration < targetDuration)
        {
            yield return null;
            float deltaTime = Mathf.Max(Time.unscaledDeltaTime, 0.0f);
            if (deltaTime <= 0.0f)
            {
                continue;
            }

            measuredDuration += deltaTime;
            metrics.Observe(deltaTime, Application.isFocused);
            profilerRecorders.Observe();
        }

        FireChampionProfilerRecorderSnapshot profilerSnapshot = profilerRecorders.Snapshot();
        profilerRecorders.Dispose();

        FireChampionQaPerformanceResult result = new FireChampionQaPerformanceResult
        {
            warmupSeconds = warmupElapsed,
            targetDurationSeconds = targetDuration,
            measuredDurationSeconds = measuredDuration,
            metrics = metrics,
            allocatedMemoryStartMb = allocatedMemoryStartMb,
            allocatedMemoryEndMb = ToMegabytes(Profiler.GetTotalAllocatedMemoryLong()),
            gcMemoryStartMb = gcMemoryStartMb,
            gcMemoryEndMb = ToMegabytes(GC.GetTotalMemory(false)),
            screenWidth = Screen.width,
            screenHeight = Screen.height,
            targetFrameRate = Application.targetFrameRate,
            vSyncCount = QualitySettings.vSyncCount,
            profilerRecorders = profilerSnapshot,
            graphicsDevice = SystemInfo.graphicsDeviceType.ToString(),
            fullScreenMode = Screen.fullScreenMode.ToString(),
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString()
        };
        result.FinalizeAssessment();
        if (FireChampionQaReportWriter.TryWriteAllText("performance", outputPath, result.BuildReport()))
        {
            Debug.Log("Fire Champion QA performance report written: " + outputPath + " (passed=" + result.passed + ")");
        }

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    private static double ToMegabytes(long bytes)
    {
        return bytes / (1024.0 * 1024.0);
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
            return Mathf.Clamp(parsed, 1.0f, 600.0f);
        }

        return fallback;
    }

    private static float ParseWarmup(string value, float fallback)
    {
        float parsed;
        if (float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out parsed))
        {
            return Mathf.Clamp(parsed, 0.0f, 30.0f);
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
