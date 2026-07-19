using System;

public static class FireChampionNetworkProtocol
{
    public const int MaximumPacketCharacters = 16384;
    public const float MaximumWorldX = 32.0f;
    public const float MinimumWorldY = -8.0f;
    public const float MaximumWorldY = 32.0f;
    public const float MaximumMotionMagnitude = 128.0f;
    public const float MaximumEnergy = 100.0f;
    public const int MaximumScore = 100;
    public const int MaximumGames = 9;
    public const int MaximumCatalogIndex = 63;
    public const int MaximumRuleValue = 100;
    public const int MaximumStatValue = 1000000;
    public const int MaximumSummaryCharacters = 4096;
    public const float MaximumSwingTimer = 10.0f;

    public static bool IsOversized(string line)
    {
        return line != null && line.Length > MaximumPacketCharacters;
    }

    public static bool TryDecodeInput(string payload, out GameInput input)
    {
        input = new GameInput();
        if (string.IsNullOrEmpty(payload))
        {
            return false;
        }

        string[] parts = payload.Split(',');
        if (parts.Length != 6 && parts.Length != 7)
        {
            return false;
        }

        int horizontal;
        int vertical;
        bool jumpPressed;
        bool swingPressed;
        bool skillPressed;
        bool skillHeld;
        bool dropIntent = false;
        if (!int.TryParse(parts[0], out horizontal)
            || !int.TryParse(parts[1], out vertical)
            || horizontal < -1 || horizontal > 1
            || vertical < -1 || vertical > 1
            || !TryParseBool01(parts[2], out jumpPressed)
            || !TryParseBool01(parts[3], out swingPressed)
            || !TryParseBool01(parts[4], out skillPressed)
            || !TryParseBool01(parts[5], out skillHeld)
            || (parts.Length == 7 && !TryParseBool01(parts[6], out dropIntent)))
        {
            return false;
        }

        input.horizontal = horizontal;
        input.vertical = vertical;
        input.jumpPressed = jumpPressed;
        input.swingPressed = swingPressed;
        input.skillPressed = skillPressed;
        input.skillHeld = skillHeld;
        input.dropIntent = dropIntent;
        return true;
    }

    public static bool TryDecodeSnapshot(string payload, out GameSnapshot snapshot)
    {
        snapshot = null;
        if (string.IsNullOrEmpty(payload))
        {
            return false;
        }

        int fieldCount = CountFields(payload, '|');
        if (fieldCount != 16 && fieldCount != 21 && fieldCount != 34 && fieldCount != 42 && fieldCount != 50)
        {
            return false;
        }

        if (!GameSnapshot.TryDecode(payload, out snapshot) || snapshot == null)
        {
            return false;
        }

        return IsSnapshotWithinEnvelope(snapshot);
    }

    public static bool IsSnapshotWithinEnvelope(GameSnapshot snapshot)
    {
        if (snapshot == null)
        {
            return false;
        }

        bool baseStateValid = IsInRange(snapshot.leftX, -MaximumWorldX, MaximumWorldX)
            && IsInRange(snapshot.leftY, MinimumWorldY, MaximumWorldY)
            && IsInRange(snapshot.rightX, -MaximumWorldX, MaximumWorldX)
            && IsInRange(snapshot.rightY, MinimumWorldY, MaximumWorldY)
            && IsInRange(snapshot.ballX, -MaximumWorldX, MaximumWorldX)
            && IsInRange(snapshot.ballY, MinimumWorldY, MaximumWorldY)
            && IsInRange(snapshot.ballVx, -MaximumMotionMagnitude, MaximumMotionMagnitude)
            && IsInRange(snapshot.ballVy, -MaximumMotionMagnitude, MaximumMotionMagnitude)
            && IsInRange(snapshot.leftEnergy, 0.0f, MaximumEnergy)
            && IsInRange(snapshot.rightEnergy, 0.0f, MaximumEnergy)
            && IsInRange(snapshot.ballSpin, -MaximumMotionMagnitude, MaximumMotionMagnitude)
            && IsIntInRange(snapshot.leftScore, 0, MaximumScore)
            && IsIntInRange(snapshot.rightScore, 0, MaximumScore)
            && (snapshot.leftFacing == -1 || snapshot.leftFacing == 1)
            && (snapshot.rightFacing == -1 || snapshot.rightFacing == 1)
            && (snapshot.server == 0 || snapshot.server == 1)
            && IsIntInRange(snapshot.leftGames, 0, MaximumGames)
            && IsIntInRange(snapshot.rightGames, 0, MaximumGames)
            && SafeLength(snapshot.summaryTitle) <= MaximumSummaryCharacters
            && SafeLength(snapshot.summaryDetails) <= MaximumSummaryCharacters;
        if (!baseStateValid)
        {
            return false;
        }

        if (snapshot.hasMetadata)
        {
            bool rulesValid = IsIntInRange(snapshot.leftCharacter, 0, MaximumCatalogIndex)
                && IsIntInRange(snapshot.rightCharacter, 0, MaximumCatalogIndex)
                && IsIntInRange(snapshot.selectedCourt, 0, MaximumCatalogIndex)
                && IsIntInRange(snapshot.leftCosmetic, 0, MaximumCatalogIndex)
                && IsIntInRange(snapshot.rightCosmetic, 0, MaximumCatalogIndex)
                && IsIntInRange(snapshot.pointsToWin, 1, MaximumRuleValue)
                && IsIntInRange(snapshot.winBy, 1, snapshot.pointsToWin)
                && IsIntInRange(snapshot.hardCap, snapshot.pointsToWin, MaximumRuleValue)
                && IsIntInRange(snapshot.bestOf, 1, MaximumGames)
                && snapshot.bestOf % 2 == 1;
            if (!rulesValid)
            {
                return false;
            }
        }

        if (snapshot.hasMatchState)
        {
            bool winnerValid = snapshot.matchOver
                ? snapshot.matchWinner == 0 || snapshot.matchWinner == 1
                : snapshot.matchWinner == -1;
            bool statsValid = IsIntInRange(snapshot.rallyHits, 0, MaximumStatValue)
                && IsIntInRange(snapshot.longestRally, 0, MaximumStatValue)
                && IsIntInRange(snapshot.smashes, 0, MaximumStatValue)
                && IsIntInRange(snapshot.smashWinners, 0, MaximumStatValue)
                && IsIntInRange(snapshot.errors, 0, MaximumStatValue)
                && IsIntInRange(snapshot.skillsUsed, 0, MaximumStatValue)
                && IsIntInRange(snapshot.serveFaults, 0, MaximumStatValue)
                && snapshot.rallyHits <= snapshot.longestRally
                && snapshot.smashWinners <= snapshot.smashes;
            if (!winnerValid || !statsValid)
            {
                return false;
            }
        }

        if (snapshot.hasAnimationState)
        {
            return IsInRange(snapshot.leftVy, -MaximumMotionMagnitude, MaximumMotionMagnitude)
                && IsInRange(snapshot.rightVy, -MaximumMotionMagnitude, MaximumMotionMagnitude)
                && IsInRange(snapshot.leftSwingTimer, 0.0f, MaximumSwingTimer)
                && IsInRange(snapshot.rightSwingTimer, 0.0f, MaximumSwingTimer)
                && snapshot.leftVisualMoveDirection >= -1
                && snapshot.leftVisualMoveDirection <= 1
                && snapshot.rightVisualMoveDirection >= -1
                && snapshot.rightVisualMoveDirection <= 1;
        }

        return true;
    }

    public static bool TryDecodePing(string payload, out int pingId, out long sentTicks)
    {
        pingId = 0;
        sentTicks = 0;
        if (string.IsNullOrEmpty(payload))
        {
            return false;
        }

        string[] parts = payload.Split('|');
        return parts.Length == 2
            && int.TryParse(parts[0], out pingId)
            && long.TryParse(parts[1], out sentTicks)
            && pingId > 0
            && sentTicks > 0;
    }

    private static bool TryParseBool01(string value, out bool result)
    {
        if (value == "0")
        {
            result = false;
            return true;
        }

        if (value == "1")
        {
            result = true;
            return true;
        }

        result = false;
        return false;
    }

    private static int CountFields(string value, char separator)
    {
        int count = 1;
        for (int i = 0; i < value.Length; i++)
        {
            if (value[i] == separator)
            {
                count++;
            }
        }

        return count;
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }

    private static bool IsInRange(float value, float minimum, float maximum)
    {
        return IsFinite(value) && value >= minimum && value <= maximum;
    }

    private static bool IsIntInRange(int value, int minimum, int maximum)
    {
        return value >= minimum && value <= maximum;
    }

    private static int SafeLength(string value)
    {
        return string.IsNullOrEmpty(value) ? 0 : value.Length;
    }
}
