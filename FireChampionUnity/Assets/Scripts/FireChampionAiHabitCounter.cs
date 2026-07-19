using UnityEngine;

public enum FireChampionAiHabitCounterKind
{
    None,
    High,
    Flat,
    Smash,
    Drop
}

public static class FireChampionAiHabitCounter
{
    public const string HighBanner = "AI 后撤应对你的高远球";
    public const string FlatBanner = "AI 调整站位应对你的平抽";
    public const string SmashBanner = "AI 后撤防备你的扣杀";
    public const string DropBanner = "AI 前压防备你的短吊";

    public static FireChampionAiHabitCounterKind Resolve(ProfileData profile, BalanceAi tuning, int recentSamples)
    {
        if (profile == null)
        {
            return FireChampionAiHabitCounterKind.None;
        }

        tuning = tuning ?? new BalanceAi();
        if (recentSamples < tuning.habitMinimumSamples)
        {
            return FireChampionAiHabitCounterKind.None;
        }

        if (IsUniqueMaximum(profile.aiDropRatio, profile.aiHighRatio, profile.aiFlatRatio, profile.aiSmashRatio)
            && profile.aiDropRatio > tuning.habitThreshold
            && profile.aiDropRatio > tuning.dropRatioThreshold)
        {
            return FireChampionAiHabitCounterKind.Drop;
        }

        float legacyDominantBias = Mathf.Max(profile.aiHighRatio, Mathf.Max(profile.aiFlatRatio, profile.aiSmashRatio));
        if (legacyDominantBias <= tuning.habitThreshold)
        {
            return FireChampionAiHabitCounterKind.None;
        }

        // Preserve the original H/F/S stacking order for mixed habits.
        if (profile.aiSmashRatio > tuning.smashRatioThreshold)
        {
            return FireChampionAiHabitCounterKind.Smash;
        }

        if (profile.aiFlatRatio > tuning.flatRatioThreshold)
        {
            return FireChampionAiHabitCounterKind.Flat;
        }

        return FireChampionAiHabitCounterKind.High;
    }

    public static float AdjustTargetX(FireChampionAiHabitCounterKind kind, BalanceAi tuning, Side side, float targetX)
    {
        tuning = tuning ?? new BalanceAi();
        float backDirection = side == Side.Right ? 1.0f : -1.0f;
        if (kind == FireChampionAiHabitCounterKind.Drop)
        {
            return targetX - backDirection * tuning.dropCounterOffset;
        }

        if (kind == FireChampionAiHabitCounterKind.None)
        {
            return targetX;
        }

        targetX += backDirection * tuning.habitOffset;
        if (kind == FireChampionAiHabitCounterKind.Smash)
        {
            targetX += backDirection * tuning.smashCounterOffset;
        }
        else if (kind == FireChampionAiHabitCounterKind.Flat)
        {
            targetX -= backDirection * tuning.flatCounterOffset;
        }

        return targetX;
    }

    public static string BannerText(FireChampionAiHabitCounterKind kind)
    {
        if (kind == FireChampionAiHabitCounterKind.High) return HighBanner;
        if (kind == FireChampionAiHabitCounterKind.Flat) return FlatBanner;
        if (kind == FireChampionAiHabitCounterKind.Smash) return SmashBanner;
        if (kind == FireChampionAiHabitCounterKind.Drop) return DropBanner;
        return "";
    }

    private static bool IsUniqueMaximum(float candidate, float otherA, float otherB, float otherC)
    {
        return candidate > otherA && candidate > otherB && candidate > otherC;
    }
}
