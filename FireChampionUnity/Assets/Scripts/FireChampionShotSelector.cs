public static class FireChampionShotSelector
{
    public static ShotType Resolve(
        GameInput input,
        string characterCode,
        bool abilitiesEnabled,
        bool skillActive,
        bool ultimateActive,
        float shuttleHeight,
        BalanceShotTuning tuning)
    {
        BalanceShotTuning safeTuning = tuning ?? new BalanceShotTuning();
        if (input.vertical > 0)
        {
            return ShotType.High;
        }

        // Down + swing stays a smash above the role threshold and becomes a short drop below it.
        if (input.vertical < 0 && shuttleHeight > safeTuning.smashInputHeight)
        {
            return ShotType.Smash;
        }

        bool heavyPowerWindow = characterCode == "HEAVY"
            && abilitiesEnabled
            && (skillActive || ultimateActive);
        if (input.vertical < 0 && heavyPowerWindow && shuttleHeight > safeTuning.heavySkillSmashHeight)
        {
            return ShotType.Smash;
        }

        if (input.dropIntent)
        {
            return ShotType.Drop;
        }

        if (characterCode == "TRICK" && skillActive)
        {
            return ShotType.Drop;
        }

        return ShotType.Flat;
    }
}
