using System;
using UnityEngine;

public static class FireChampionProfileRuntime
{
    public const int MaxNicknameLength = 24;

    private static readonly Color FallbackAccent = new Color(0.85f, 0.9f, 1.0f, 1.0f);

    public static ProfileData NormalizeProfile(
        ProfileData profile,
        CharacterConfig[] roster,
        CourtConfig[] courts,
        CosmeticConfig[] cosmetics,
        int tournamentRoundCount,
        int habitRecentWindowSamples = FireChampionShotHabitMemory.FallbackWindowSamples)
    {
        ProfileData normalized = FireChampionProfileSemantics.NormalizeLoaded(profile);

        if (normalized.p1 == null)
        {
            normalized.p1 = KeyBinding.DefaultP1();
        }

        if (normalized.p2 == null)
        {
            normalized.p2 = KeyBinding.DefaultP2();
        }

        normalized.selectedLeftCharacter = ClampIndex(normalized.selectedLeftCharacter, roster);
        normalized.selectedRightCharacter = ClampIndex(normalized.selectedRightCharacter, roster);
        normalized.selectedLeftCosmetic = ClampIndex(normalized.selectedLeftCosmetic, cosmetics);
        normalized.selectedRightCosmetic = ClampIndex(normalized.selectedRightCosmetic, cosmetics);
        normalized.selectedCourt = ClampIndex(normalized.selectedCourt, courts);
        normalized.nickname = ClampNickname(normalized.nickname);
        normalized.NormalizeTournamentRun(Mathf.Max(0, tournamentRoundCount));
        normalized.NormalizeAiMemory(habitRecentWindowSamples);
        return normalized;
    }

    public static string ClampNickname(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return "Player";
        }

        string trimmed = value.Trim();
        return trimmed.Length > MaxNicknameLength ? trimmed.Substring(0, MaxNicknameLength) : trimmed;
    }

    public static Color ActorAccent(PlayerActor player, CharacterConfig[] roster, CosmeticConfig[] cosmetics, ProfileData profile)
    {
        if (roster == null || roster.Length == 0)
        {
            return FallbackAccent;
        }

        int characterIndex = Mathf.Clamp(player == null ? 0 : player.characterIndex, 0, roster.Length - 1);
        Color baseAccent = roster[characterIndex] == null ? FallbackAccent : roster[characterIndex].accent;
        if (cosmetics == null || cosmetics.Length == 0 || profile == null)
        {
            return baseAccent;
        }

        int selectedCosmetic = player != null && player.side == Side.Right
            ? profile.selectedRightCosmetic
            : profile.selectedLeftCosmetic;
        CosmeticConfig cosmetic = cosmetics[Mathf.Clamp(selectedCosmetic, 0, cosmetics.Length - 1)];
        if (cosmetic == null || string.Equals(cosmetic.id, "default", StringComparison.OrdinalIgnoreCase))
        {
            return baseAccent;
        }

        return Color.Lerp(baseAccent, cosmetic.tint, Mathf.Clamp01(cosmetic.tintBlend));
    }

    private static int ClampIndex<T>(int value, T[] values)
    {
        return values == null || values.Length == 0 ? 0 : Mathf.Clamp(value, 0, values.Length - 1);
    }
}
