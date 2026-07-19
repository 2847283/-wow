using System;
using System.Globalization;
using System.Text;

public sealed class FireChampionFrameTimeMetrics
{
    private const double BucketWidthMs = 0.25;
    private const int BucketCount = 1000;
    private const double LongFrameThresholdMs = 33.333;
    private const double SevereFrameThresholdMs = 100.0;
    private readonly int[] buckets = new int[BucketCount];
    private int overflowFrames;
    private double totalFrameMs;
    private double bestFrameMs = double.MaxValue;
    private double worstFrameMs;

    public int FrameCount { get; private set; }
    public int FocusedFrameCount { get; private set; }
    public int InvalidSampleCount { get; private set; }
    public int LongFrameCount { get; private set; }
    public int SevereFrameCount { get; private set; }

    public double AverageFrameMs
    {
        get { return FrameCount > 0 ? totalFrameMs / FrameCount : 0.0; }
    }

    public double BestFrameMs
    {
        get { return FrameCount > 0 ? bestFrameMs : 0.0; }
    }

    public double WorstFrameMs
    {
        get { return worstFrameMs; }
    }

    public double FocusRatio
    {
        get { return FrameCount > 0 ? (double)FocusedFrameCount / FrameCount : 0.0; }
    }

    public void Observe(float frameSeconds, bool focused)
    {
        if (float.IsNaN(frameSeconds) || float.IsInfinity(frameSeconds) || frameSeconds <= 0.0f)
        {
            InvalidSampleCount++;
            return;
        }

        double frameMs = frameSeconds * 1000.0;
        FrameCount++;
        if (focused) FocusedFrameCount++;
        if (frameMs >= LongFrameThresholdMs) LongFrameCount++;
        if (frameMs >= SevereFrameThresholdMs) SevereFrameCount++;

        totalFrameMs += frameMs;
        bestFrameMs = Math.Min(bestFrameMs, frameMs);
        worstFrameMs = Math.Max(worstFrameMs, frameMs);

        int bucketIndex = (int)Math.Ceiling(frameMs / BucketWidthMs) - 1;
        if (bucketIndex < 0) bucketIndex = 0;
        if (bucketIndex >= buckets.Length)
        {
            overflowFrames++;
            return;
        }

        buckets[bucketIndex]++;
    }

    public double Percentile(double ratio)
    {
        if (FrameCount <= 0)
        {
            return 0.0;
        }

        double normalized = Math.Max(0.0, Math.Min(1.0, ratio));
        int targetRank = Math.Max(1, (int)Math.Ceiling(FrameCount * normalized));
        int observed = 0;
        for (int i = 0; i < buckets.Length; i++)
        {
            observed += buckets[i];
            if (observed >= targetRank)
            {
                return (i + 1) * BucketWidthMs;
            }
        }

        return overflowFrames > 0 ? worstFrameMs : buckets.Length * BucketWidthMs;
    }
}

public sealed class FireChampionQaPerformanceResult
{
    public double warmupSeconds;
    public double targetDurationSeconds;
    public double measuredDurationSeconds;
    public FireChampionFrameTimeMetrics metrics;
    public double allocatedMemoryStartMb;
    public double allocatedMemoryEndMb;
    public double gcMemoryStartMb;
    public double gcMemoryEndMb;
    public int screenWidth;
    public int screenHeight;
    public int targetFrameRate;
    public int vSyncCount;
    public FireChampionProfilerRecorderSnapshot profilerRecorders;
    public string graphicsDevice = "";
    public string fullScreenMode = "";
    public string unityVersion = "";
    public string platform = "";
    public bool durationReached;
    public bool enoughFrames;
    public bool finiteMetrics;
    public bool sampleEligible;
    public bool budgetPassed;
    public bool profilerMainThreadEvidence;
    public bool profilerMemoryEvidence;
    public bool profilerRecorderEvidence;
    public bool passed;
    public string failure = "";

    public void FinalizeAssessment()
    {
        FireChampionFrameTimeMetrics safeMetrics = metrics ?? new FireChampionFrameTimeMetrics();
        int minimumFrames = Math.Max(30, (int)Math.Ceiling(targetDurationSeconds * 30.0));
        int minimumRecorderSamples = Math.Max(30, (int)Math.Ceiling(minimumFrames * 0.9));
        double p95FrameMs = safeMetrics.Percentile(0.95);
        double p99FrameMs = safeMetrics.Percentile(0.99);
        int allowedSevereFrames = Math.Max(2, (int)Math.Ceiling(targetDurationSeconds * 0.2));

        durationReached = measuredDurationSeconds + 0.001 >= targetDurationSeconds;
        enoughFrames = safeMetrics.FrameCount >= minimumFrames;
        finiteMetrics = safeMetrics.InvalidSampleCount == 0
            && IsFinite(safeMetrics.AverageFrameMs)
            && IsFinite(safeMetrics.WorstFrameMs);
        sampleEligible = safeMetrics.FocusRatio >= 0.8
            && screenWidth >= 640
            && screenHeight >= 360
            && !string.Equals(graphicsDevice, "Null", StringComparison.OrdinalIgnoreCase)
            && !string.IsNullOrEmpty(graphicsDevice);
        budgetPassed = p95FrameMs <= 20.0
            && p99FrameMs <= 34.0
            && safeMetrics.SevereFrameCount <= allowedSevereFrames;
        profilerMainThreadEvidence = profilerRecorders != null && profilerRecorders.MainThreadEvidence(minimumRecorderSamples);
        profilerMemoryEvidence = profilerRecorders != null && profilerRecorders.MemoryEvidence(minimumRecorderSamples);
        profilerRecorderEvidence = profilerMainThreadEvidence && profilerMemoryEvidence;
        passed = durationReached && enoughFrames && finiteMetrics && sampleEligible && budgetPassed && profilerRecorderEvidence;

        if (!durationReached) failure = "Measurement duration was not reached.";
        else if (!enoughFrames) failure = "Fewer than 30 measured frames per second were observed.";
        else if (!finiteMetrics) failure = "Frame-time samples contained invalid values.";
        else if (!sampleEligible) failure = "Window focus or graphics context was insufficient for visible-rendering evidence.";
        else if (!budgetPassed) failure = "Frame-time percentile or severe-frame budget was exceeded.";
        else if (!profilerMainThreadEvidence) failure = "Unity ProfilerRecorder did not provide sufficient main-thread timing samples.";
        else if (!profilerMemoryEvidence) failure = "Unity ProfilerRecorder did not provide sufficient memory samples.";
        else failure = "";
    }

    public string BuildReport()
    {
        FireChampionFrameTimeMetrics safeMetrics = metrics ?? new FireChampionFrameTimeMetrics();
        double averageFrameMs = safeMetrics.AverageFrameMs;
        double averageFps = averageFrameMs > 0.0001 ? 1000.0 / averageFrameMs : 0.0;
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion QA Performance Report");
        Append(builder, "passed", passed);
        Append(builder, "durationReached", durationReached);
        Append(builder, "enoughFrames", enoughFrames);
        Append(builder, "finiteMetrics", finiteMetrics);
        Append(builder, "sampleEligible", sampleEligible);
        Append(builder, "budgetPassed", budgetPassed);
        Append(builder, "profilerMainThreadEvidence", profilerMainThreadEvidence);
        Append(builder, "profilerMemoryEvidence", profilerMemoryEvidence);
        Append(builder, "profilerRecorderEvidence", profilerRecorderEvidence);
        Append(builder, "warmupSeconds", warmupSeconds);
        Append(builder, "targetDurationSeconds", targetDurationSeconds);
        Append(builder, "measuredDurationSeconds", measuredDurationSeconds);
        Append(builder, "frameCount", safeMetrics.FrameCount);
        Append(builder, "focusedFrameCount", safeMetrics.FocusedFrameCount);
        Append(builder, "focusRatio", safeMetrics.FocusRatio);
        Append(builder, "invalidSampleCount", safeMetrics.InvalidSampleCount);
        Append(builder, "averageFps", averageFps);
        Append(builder, "averageFrameMs", averageFrameMs);
        Append(builder, "p50FrameMs", safeMetrics.Percentile(0.50));
        Append(builder, "p95FrameMs", safeMetrics.Percentile(0.95));
        Append(builder, "p99FrameMs", safeMetrics.Percentile(0.99));
        Append(builder, "worstFrameMs", safeMetrics.WorstFrameMs);
        Append(builder, "bestFrameMs", safeMetrics.BestFrameMs);
        Append(builder, "longFrameCount", safeMetrics.LongFrameCount);
        Append(builder, "severeFrameCount", safeMetrics.SevereFrameCount);
        Append(builder, "allocatedMemoryStartMb", allocatedMemoryStartMb);
        Append(builder, "allocatedMemoryEndMb", allocatedMemoryEndMb);
        Append(builder, "allocatedMemoryDeltaMb", allocatedMemoryEndMb - allocatedMemoryStartMb);
        Append(builder, "gcMemoryStartMb", gcMemoryStartMb);
        Append(builder, "gcMemoryEndMb", gcMemoryEndMb);
        Append(builder, "gcMemoryDeltaMb", gcMemoryEndMb - gcMemoryStartMb);
        AppendProfilerRecorder(builder, "profilerMainThread", profilerRecorders == null ? null : profilerRecorders.mainThread, true);
        AppendProfilerRecorder(builder, "profilerGcAllocatedInFrame", profilerRecorders == null ? null : profilerRecorders.gcAllocatedInFrame, false);
        AppendProfilerRecorder(builder, "profilerGcUsedMemory", profilerRecorders == null ? null : profilerRecorders.gcUsedMemory, false);
        AppendProfilerRecorder(builder, "profilerTotalUsedMemory", profilerRecorders == null ? null : profilerRecorders.totalUsedMemory, false);
        Append(builder, "screenWidth", screenWidth);
        Append(builder, "screenHeight", screenHeight);
        Append(builder, "targetFrameRate", targetFrameRate);
        Append(builder, "vSyncCount", vSyncCount);
        builder.AppendLine("graphicsDevice=" + graphicsDevice);
        builder.AppendLine("fullScreenMode=" + fullScreenMode);
        builder.AppendLine("unityVersion=" + unityVersion);
        builder.AppendLine("platform=" + platform);
        builder.AppendLine("failure=" + failure);
        return builder.ToString();
    }

    private static void AppendProfilerRecorder(StringBuilder builder, string prefix, FireChampionProfilerMetricSnapshot metric, bool includeMilliseconds)
    {
        FireChampionProfilerMetricSnapshot safe = metric ?? new FireChampionProfilerMetricSnapshot();
        builder.AppendLine(prefix + "Category=" + safe.category);
        builder.AppendLine(prefix + "Name=" + safe.name);
        builder.AppendLine(prefix + "Unit=" + safe.unit);
        Append(builder, prefix + "Valid", safe.valid);
        Append(builder, prefix + "Running", safe.running);
        Append(builder, prefix + "Samples", safe.samples);
        Append(builder, prefix + "InvalidSamples", safe.invalidSamples);
        Append(builder, prefix + "FirstRaw", safe.firstRaw);
        Append(builder, prefix + "LastRaw", safe.lastRaw);
        Append(builder, prefix + "AverageRaw", safe.averageRaw);
        Append(builder, prefix + "MaxRaw", safe.maxRaw);
        if (includeMilliseconds)
        {
            Append(builder, prefix + "AverageMs", safe.AverageMilliseconds);
            Append(builder, prefix + "MaxMs", safe.MaxMilliseconds);
        }
        else
        {
            Append(builder, prefix + "LastMb", safe.LastMegabytes);
            Append(builder, prefix + "MaxMb", safe.MaxMegabytes);
        }
        builder.AppendLine(prefix + "Failure=" + safe.failure);
    }

    private static bool IsFinite(double value)
    {
        return !double.IsNaN(value) && !double.IsInfinity(value);
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }

    private static void Append(StringBuilder builder, string key, double value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString("0.###", CultureInfo.InvariantCulture));
    }
}
