using System;
using UnityEngine;

public static class FireChampionAiRoleTactics
{
    private static readonly BalanceAiRoleStyle NeutralStyle = new BalanceAiRoleStyle
    {
        code = "CORE",
        dropChanceMultiplier = 1.0f,
        liftChanceMultiplier = 1.0f,
        smashChanceMultiplier = 1.0f,
        skillNearMultiplier = 1.0f,
        skillRepositionMultiplier = 1.0f
    };

    public static BalanceAiRoleStyle Resolve(BalanceAi tuning, CharacterConfig character)
    {
        if (tuning == null || tuning.roleStyles == null || character == null)
        {
            return NeutralStyle;
        }

        for (int i = 0; i < tuning.roleStyles.Length; i++)
        {
            BalanceAiRoleStyle style = tuning.roleStyles[i];
            if (style != null && string.Equals(style.code, character.code, StringComparison.OrdinalIgnoreCase))
            {
                return style;
            }
        }

        return NeutralStyle;
    }

    public static float AdjustProbability(float baseChance, float multiplier)
    {
        return Mathf.Clamp01(baseChance * Mathf.Max(0.0f, multiplier));
    }

    public static bool IsUsefulSkillWindow(
        BalanceAi tuning,
        CharacterConfig character,
        bool ballComing,
        float racketDistance,
        float targetDisplacement)
    {
        if (!ballComing || tuning == null)
        {
            return false;
        }

        BalanceAiRoleStyle style = Resolve(tuning, character);
        float nearThreshold = tuning.skillThreatDistance * Mathf.Max(0.1f, style.skillNearMultiplier);
        float repositionThreshold = tuning.skillRepositionDistance * Mathf.Max(0.1f, style.skillRepositionMultiplier);
        return racketDistance <= nearThreshold || targetDisplacement >= repositionThreshold;
    }
}
