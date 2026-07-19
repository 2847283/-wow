using System;
using Unity.Profiling;

public sealed class FireChampionProfilerMetricSnapshot
{
    public string category = "";
    public string name = "";
    public string unit = "";
    public bool valid;
    public bool running;
    public int samples;
    public int invalidSamples;
    public double firstRaw;
    public double lastRaw;
    public double minRaw;
    public double maxRaw;
    public double averageRaw;
    public string failure = "";

    public bool HasEvidence(int minimumSamples, bool requirePositiveValue)
    {
        return valid
            && running
            && samples >= minimumSamples
            && invalidSamples == 0
            && IsFinite(firstRaw)
            && IsFinite(lastRaw)
            && IsFinite(minRaw)
            && IsFinite(maxRaw)
            && IsFinite(averageRaw)
            && (!requirePositiveValue || maxRaw > 0.0);
    }

    public double AverageMilliseconds
    {
        get { return ConvertTimeToMilliseconds(averageRaw, unit); }
    }

    public double MaxMilliseconds
    {
        get { return ConvertTimeToMilliseconds(maxRaw, unit); }
    }

    public double LastMegabytes
    {
        get { return lastRaw / (1024.0 * 1024.0); }
    }

    public double MaxMegabytes
    {
        get { return maxRaw / (1024.0 * 1024.0); }
    }

    private static double ConvertTimeToMilliseconds(double value, string rawUnit)
    {
        string normalized = (rawUnit ?? "").ToLowerInvariant();
        if (normalized.Contains("nanosecond")) return value / 1000000.0;
        if (normalized.Contains("microsecond")) return value / 1000.0;
        if (normalized.Contains("millisecond")) return value;
        if (normalized.Contains("second")) return value * 1000.0;
        return value / 1000000.0;
    }

    private static bool IsFinite(double value)
    {
        return !double.IsNaN(value) && !double.IsInfinity(value);
    }
}

public sealed class FireChampionProfilerRecorderSnapshot
{
    public FireChampionProfilerMetricSnapshot mainThread = new FireChampionProfilerMetricSnapshot();
    public FireChampionProfilerMetricSnapshot gcAllocatedInFrame = new FireChampionProfilerMetricSnapshot();
    public FireChampionProfilerMetricSnapshot gcUsedMemory = new FireChampionProfilerMetricSnapshot();
    public FireChampionProfilerMetricSnapshot totalUsedMemory = new FireChampionProfilerMetricSnapshot();

    public bool MainThreadEvidence(int minimumSamples)
    {
        return mainThread != null && mainThread.HasEvidence(minimumSamples, true);
    }

    public bool MemoryEvidence(int minimumSamples)
    {
        return (gcUsedMemory != null && gcUsedMemory.HasEvidence(minimumSamples, true))
            || (totalUsedMemory != null && totalUsedMemory.HasEvidence(minimumSamples, true));
    }
}

public sealed class FireChampionProfilerRecorderSet : IDisposable
{
    private readonly RecorderMetric mainThread;
    private readonly RecorderMetric gcAllocatedInFrame;
    private readonly RecorderMetric gcUsedMemory;
    private readonly RecorderMetric totalUsedMemory;

    public FireChampionProfilerRecorderSet()
    {
        mainThread = new RecorderMetric(ProfilerCategory.Internal, "Internal", "CPU Main Thread Frame Time");
        gcAllocatedInFrame = new RecorderMetric(ProfilerCategory.Memory, "Memory", "GC Allocated In Frame");
        gcUsedMemory = new RecorderMetric(ProfilerCategory.Memory, "Memory", "GC Used Memory");
        totalUsedMemory = new RecorderMetric(ProfilerCategory.Memory, "Memory", "Total Used Memory");
    }

    public void Observe()
    {
        mainThread.Observe();
        gcAllocatedInFrame.Observe();
        gcUsedMemory.Observe();
        totalUsedMemory.Observe();
    }

    public FireChampionProfilerRecorderSnapshot Snapshot()
    {
        return new FireChampionProfilerRecorderSnapshot
        {
            mainThread = mainThread.Snapshot(),
            gcAllocatedInFrame = gcAllocatedInFrame.Snapshot(),
            gcUsedMemory = gcUsedMemory.Snapshot(),
            totalUsedMemory = totalUsedMemory.Snapshot()
        };
    }

    public void Dispose()
    {
        mainThread.Dispose();
        gcAllocatedInFrame.Dispose();
        gcUsedMemory.Dispose();
        totalUsedMemory.Dispose();
    }

    private sealed class RecorderMetric : IDisposable
    {
        private ProfilerRecorder recorder;
        private readonly string category;
        private readonly string name;
        private string unit = "Unavailable";
        private bool valid;
        private bool running;
        private int samples;
        private int invalidSamples;
        private double firstRaw;
        private double lastRaw;
        private double minRaw = double.MaxValue;
        private double maxRaw;
        private double totalRaw;
        private string failure = "";

        public RecorderMetric(ProfilerCategory profilerCategory, string categoryName, string metricName)
        {
            category = categoryName;
            name = metricName;
            try
            {
                recorder = ProfilerRecorder.StartNew(
                    profilerCategory,
                    metricName,
                    1,
                    ProfilerRecorderOptions.Default | ProfilerRecorderOptions.StartImmediately);
                valid = recorder.Valid;
                running = recorder.IsRunning;
                if (valid)
                {
                    unit = recorder.UnitType.ToString();
                }
            }
            catch (Exception exception)
            {
                failure = exception.GetType().Name + ": " + exception.Message;
            }
        }

        public void Observe()
        {
            valid = recorder.Valid;
            running = recorder.IsRunning;
            if (!valid || !running)
            {
                return;
            }

            long raw = recorder.LastValue;
            if (raw < 0)
            {
                invalidSamples++;
                return;
            }

            if (samples == 0)
            {
                firstRaw = raw;
            }

            samples++;
            lastRaw = raw;
            minRaw = Math.Min(minRaw, raw);
            maxRaw = Math.Max(maxRaw, raw);
            totalRaw += raw;
        }

        public FireChampionProfilerMetricSnapshot Snapshot()
        {
            return new FireChampionProfilerMetricSnapshot
            {
                category = category,
                name = name,
                unit = unit,
                valid = valid,
                running = running,
                samples = samples,
                invalidSamples = invalidSamples,
                firstRaw = samples > 0 ? firstRaw : 0.0,
                lastRaw = samples > 0 ? lastRaw : 0.0,
                minRaw = samples > 0 ? minRaw : 0.0,
                maxRaw = samples > 0 ? maxRaw : 0.0,
                averageRaw = samples > 0 ? totalRaw / samples : 0.0,
                failure = failure
            };
        }

        public void Dispose()
        {
            recorder.Dispose();
        }
    }
}
