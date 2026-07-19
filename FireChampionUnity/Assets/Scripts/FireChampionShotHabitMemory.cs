using System.Text;
using UnityEngine;

public static class FireChampionShotHabitMemory
{
    public const int FallbackWindowSamples = 36;
    public const int MaximumWindowSamples = 256;

    public static void Record(ProfileData profile, ShotType shot, int requestedWindowSamples)
    {
        if (profile == null)
        {
            return;
        }

        char code;
        if (!TryGetCode(shot, out code))
        {
            return;
        }

        int windowSamples = NormalizeWindowSize(requestedWindowSamples, 1);
        Normalize(profile, windowSamples);
        if (code == 'H') profile.aiHighSamples++;
        else if (code == 'F') profile.aiFlatSamples++;
        else if (code == 'S') profile.aiSmashSamples++;
        else if (code == 'D') profile.aiDropSamples++;

        string history = (profile.aiRecentShotHistory ?? "") + code;
        profile.aiRecentShotHistory = history.Length <= windowSamples
            ? history
            : history.Substring(history.Length - windowSamples);
        RecalculateRatios(profile);
    }

    public static void Normalize(ProfileData profile, int requestedWindowSamples)
    {
        if (profile == null)
        {
            return;
        }

        profile.aiHighSamples = Mathf.Max(0, profile.aiHighSamples);
        profile.aiFlatSamples = Mathf.Max(0, profile.aiFlatSamples);
        profile.aiSmashSamples = Mathf.Max(0, profile.aiSmashSamples);
        profile.aiDropSamples = Mathf.Max(0, profile.aiDropSamples);
        int windowSamples = NormalizeWindowSize(requestedWindowSamples, 1);
        string sanitized = Sanitize(profile.aiRecentShotHistory, windowSamples);
        if (sanitized.Length == 0 && LifetimeSampleCount(profile) > 0)
        {
            // Legacy profiles contain only totals. Seed a stable, proportion-preserving window once.
            sanitized = BuildLegacyWindow(profile, windowSamples);
        }

        profile.aiRecentShotHistory = sanitized;
        RecalculateRatios(profile);
    }

    public static int NormalizeWindowSize(int requestedWindowSamples, int minimumSamples)
    {
        int minimum = Mathf.Clamp(minimumSamples, 1, MaximumWindowSamples);
        int requested = requestedWindowSamples <= 0 ? FallbackWindowSamples : requestedWindowSamples;
        return Mathf.Clamp(requested, minimum, MaximumWindowSamples);
    }

    public static int RecentSampleCount(ProfileData profile)
    {
        if (profile == null || string.IsNullOrEmpty(profile.aiRecentShotHistory))
        {
            return 0;
        }

        int count = 0;
        for (int i = 0; i < profile.aiRecentShotHistory.Length; i++)
        {
            char code = char.ToUpperInvariant(profile.aiRecentShotHistory[i]);
            if (IsSupportedCode(code))
            {
                count++;
            }
        }

        return count;
    }

    private static int LifetimeSampleCount(ProfileData profile)
    {
        return profile.aiHighSamples + profile.aiFlatSamples + profile.aiSmashSamples + profile.aiDropSamples;
    }

    private static string Sanitize(string history, int windowSamples)
    {
        if (string.IsNullOrEmpty(history))
        {
            return "";
        }

        StringBuilder builder = new StringBuilder(Mathf.Min(history.Length, windowSamples));
        for (int i = 0; i < history.Length; i++)
        {
            char code = char.ToUpperInvariant(history[i]);
            if (IsSupportedCode(code))
            {
                builder.Append(code);
            }
        }

        if (builder.Length <= windowSamples)
        {
            return builder.ToString();
        }

        return builder.ToString(builder.Length - windowSamples, windowSamples);
    }

    private static string BuildLegacyWindow(ProfileData profile, int windowSamples)
    {
        int total = LifetimeSampleCount(profile);
        int target = Mathf.Min(total, windowSamples);
        int[] source = { profile.aiHighSamples, profile.aiFlatSamples, profile.aiSmashSamples, profile.aiDropSamples };
        int[] allocated = new int[4];
        float[] remainder = new float[4];
        int allocatedTotal = 0;
        for (int i = 0; i < source.Length; i++)
        {
            float exact = source[i] * target / (float)total;
            allocated[i] = Mathf.FloorToInt(exact);
            remainder[i] = exact - allocated[i];
            allocatedTotal += allocated[i];
        }

        while (allocatedTotal < target)
        {
            int best = 0;
            for (int i = 1; i < remainder.Length; i++)
            {
                if (remainder[i] > remainder[best])
                {
                    best = i;
                }
            }

            allocated[best]++;
            remainder[best] = -1.0f;
            allocatedTotal++;
        }

        char[] codes = { 'H', 'F', 'S', 'D' };
        int[] remaining = { allocated[0], allocated[1], allocated[2], allocated[3] };
        int[] accumulator = new int[4];
        StringBuilder history = new StringBuilder(target);
        for (int position = 0; position < target; position++)
        {
            int best = -1;
            for (int i = 0; i < remaining.Length; i++)
            {
                if (remaining[i] <= 0)
                {
                    continue;
                }

                accumulator[i] += allocated[i];
                if (best < 0 || accumulator[i] > accumulator[best])
                {
                    best = i;
                }
            }

            history.Append(codes[best]);
            accumulator[best] -= target;
            remaining[best]--;
        }

        return history.ToString();
    }

    private static void RecalculateRatios(ProfileData profile)
    {
        int high = 0;
        int flat = 0;
        int smash = 0;
        int drop = 0;
        string history = profile.aiRecentShotHistory ?? "";
        for (int i = 0; i < history.Length; i++)
        {
            if (history[i] == 'H') high++;
            else if (history[i] == 'F') flat++;
            else if (history[i] == 'S') smash++;
            else if (history[i] == 'D') drop++;
        }

        int total = high + flat + smash + drop;
        profile.aiHighRatio = total <= 0 ? 0.0f : high / (float)total;
        profile.aiFlatRatio = total <= 0 ? 0.0f : flat / (float)total;
        profile.aiSmashRatio = total <= 0 ? 0.0f : smash / (float)total;
        profile.aiDropRatio = total <= 0 ? 0.0f : drop / (float)total;
    }

    private static bool TryGetCode(ShotType shot, out char code)
    {
        if (shot == ShotType.High)
        {
            code = 'H';
            return true;
        }

        if (shot == ShotType.Flat)
        {
            code = 'F';
            return true;
        }

        if (shot == ShotType.Smash)
        {
            code = 'S';
            return true;
        }

        if (shot == ShotType.Drop)
        {
            code = 'D';
            return true;
        }

        code = '\0';
        return false;
    }

    private static bool IsSupportedCode(char code)
    {
        return code == 'H' || code == 'F' || code == 'S' || code == 'D';
    }
}
