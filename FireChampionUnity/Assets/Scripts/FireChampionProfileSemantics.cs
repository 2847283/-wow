using System;
using UnityEngine;

public static class FireChampionProfileSemantics
{
    public const float DefaultMasterVolume = 0.8f;
    public const int MaximumPersistedCounter = 100000000;

    public static ProfileData NormalizeLoaded(ProfileData profile)
    {
        ProfileData normalized = profile ?? new ProfileData();
        normalized.nickname = FireChampionProfileRuntime.ClampNickname(normalized.nickname);
        normalized.p1 = NormalizeBinding(normalized.p1, KeyBinding.DefaultP1());
        normalized.p2 = NormalizeBinding(normalized.p2, KeyBinding.DefaultP2());

        normalized.selectedLeftCharacter = NonNegative(normalized.selectedLeftCharacter);
        normalized.selectedRightCharacter = NonNegative(normalized.selectedRightCharacter);
        normalized.selectedLeftCosmetic = NonNegative(normalized.selectedLeftCosmetic);
        normalized.selectedRightCosmetic = NonNegative(normalized.selectedRightCosmetic);
        normalized.selectedCourt = NonNegative(normalized.selectedCourt);

        normalized.totalWins = Counter(normalized.totalWins);
        normalized.totalLosses = Counter(normalized.totalLosses);
        normalized.tournamentWins = Counter(normalized.tournamentWins);
        normalized.tournamentRunsStarted = Counter(normalized.tournamentRunsStarted);
        normalized.tournamentRoundsWon = Counter(normalized.tournamentRoundsWon);
        normalized.tournamentBestRoundReached = Counter(normalized.tournamentBestRoundReached);
        normalized.tournamentFinalsReached = Counter(normalized.tournamentFinalsReached);
        normalized.tournamentRunnerUps = Counter(normalized.tournamentRunnerUps);
        normalized.tournamentMedals = Counter(normalized.tournamentMedals);
        normalized.tournamentResumeRound = NonNegative(normalized.tournamentResumeRound);
        normalized.badges = NonNegative(normalized.badges);

        normalized.masterVolume = IsFinite(normalized.masterVolume)
            ? Mathf.Clamp01(normalized.masterVolume)
            : DefaultMasterVolume;

        normalized.practiceSessions = Counter(normalized.practiceSessions);
        normalized.practiceTargetAttempts = Counter(normalized.practiceTargetAttempts);
        normalized.practiceTargetHits = Mathf.Clamp(Counter(normalized.practiceTargetHits), 0, normalized.practiceTargetAttempts);
        normalized.practiceBestTargetStreak = Counter(normalized.practiceBestTargetStreak);
        normalized.practiceHitContacts = Counter(normalized.practiceHitContacts);
        normalized.practiceSweetSpotHits = Mathf.Clamp(Counter(normalized.practiceSweetSpotHits), 0, normalized.practiceHitContacts);
        normalized.practiceSolidHits = Mathf.Clamp(Counter(normalized.practiceSolidHits), 0, normalized.practiceHitContacts);
        normalized.practiceEdgeHits = Mathf.Clamp(Counter(normalized.practiceEdgeHits), 0, normalized.practiceHitContacts);
        normalized.practiceBestCleanStreak = Counter(normalized.practiceBestCleanStreak);

        normalized.aiHighSamples = Counter(normalized.aiHighSamples);
        normalized.aiFlatSamples = Counter(normalized.aiFlatSamples);
        normalized.aiSmashSamples = Counter(normalized.aiSmashSamples);
        normalized.aiDropSamples = Counter(normalized.aiDropSamples);
        FireChampionShotHabitMemory.Normalize(normalized, FireChampionShotHabitMemory.MaximumWindowSamples);
        return normalized;
    }

    public static bool HasUsableBindings(ProfileData profile)
    {
        return profile != null
            && HasUsableBinding(profile.p1)
            && HasUsableBinding(profile.p2);
    }

    public static bool TryValidateStoredJson(string json, out string failure)
    {
        failure = "";
        if (string.IsNullOrWhiteSpace(json))
        {
            failure = "empty-json";
            return false;
        }

        if (json.IndexOf("\"nickname\"", StringComparison.Ordinal) < 0
            || json.IndexOf("\"p1\"", StringComparison.Ordinal) < 0
            || json.IndexOf("\"p2\"", StringComparison.Ordinal) < 0)
        {
            failure = "missing-required-field";
            return false;
        }

        try
        {
            ProfileData parsed = JsonUtility.FromJson<ProfileData>(json);
            if (parsed == null)
            {
                failure = "null-profile";
                return false;
            }

            string bindingFailure;
            if (!TryValidateBinding(parsed.p1, out bindingFailure))
            {
                failure = "invalid-p1-" + bindingFailure;
                return false;
            }

            if (!TryValidateBinding(parsed.p2, out bindingFailure))
            {
                failure = "invalid-p2-" + bindingFailure;
                return false;
            }

            return true;
        }
        catch (Exception ex)
        {
            failure = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }

    private static bool HasUsableBinding(KeyBinding binding)
    {
        string ignored;
        return TryValidateBinding(binding, out ignored);
    }

    private static bool TryValidateBinding(KeyBinding binding, out string failure)
    {
        failure = "";
        if (binding == null) { failure = "missing"; return false; }
        if (!IsUsableKey(binding.left)) { failure = "left:" + (int)binding.left; return false; }
        if (!IsUsableKey(binding.right)) { failure = "right:" + (int)binding.right; return false; }
        if (!IsUsableKey(binding.up)) { failure = "up:" + (int)binding.up; return false; }
        if (!IsUsableKey(binding.down)) { failure = "down:" + (int)binding.down; return false; }
        if (!IsUsableKey(binding.swing)) { failure = "swing:" + (int)binding.swing; return false; }
        if (!IsUsableKey(binding.skill)) { failure = "skill:" + (int)binding.skill; return false; }
        return true;
    }

    private static KeyBinding NormalizeBinding(KeyBinding binding, KeyBinding fallback)
    {
        KeyBinding normalized = binding ?? new KeyBinding();
        normalized.left = NormalizeKey(normalized.left, fallback.left);
        normalized.right = NormalizeKey(normalized.right, fallback.right);
        normalized.up = NormalizeKey(normalized.up, fallback.up);
        normalized.down = NormalizeKey(normalized.down, fallback.down);
        normalized.swing = NormalizeKey(normalized.swing, fallback.swing);
        normalized.skill = NormalizeKey(normalized.skill, fallback.skill);
        return normalized;
    }

    private static KeyCode NormalizeKey(KeyCode value, KeyCode fallback)
    {
        return IsUsableKey(value) ? value : fallback;
    }

    private static bool IsUsableKey(KeyCode value)
    {
        return value != KeyCode.None && Enum.IsDefined(typeof(KeyCode), value);
    }

    private static int NonNegative(int value)
    {
        return Mathf.Max(0, value);
    }

    private static int Counter(int value)
    {
        return Mathf.Clamp(value, 0, MaximumPersistedCounter);
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }
}
