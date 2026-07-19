using UnityEngine;

public enum FireChampionCharacterAnimationState
{
    Idle = 0,
    Footwork = 1,
    Airborne = 2,
    Swing = 3
}

public struct FireChampionCharacterAnimationFrame
{
    public FireChampionCharacterAnimationState state;
    public int frameIndex;
    public Rect uv;

    public bool IsValid
    {
        get
        {
            return frameIndex >= 0 &&
                   frameIndex < FireChampionCharacterAnimationAssets.Columns &&
                   uv.xMin >= 0.0f &&
                   uv.yMin >= 0.0f &&
                   uv.xMax <= 1.0f &&
                   uv.yMax <= 1.0f;
        }
    }
}

public static class FireChampionCharacterAnimator
{
    public static FireChampionCharacterAnimationFrame Evaluate(
        PlayerActor player,
        float phase,
        float groundY,
        BalanceVisualTuning visuals,
        BalanceSwingTuning swing)
    {
        BalanceCharacterAnimationTuning tuning = visuals == null || visuals.characterAnimation == null
            ? new BalanceCharacterAnimationTuning()
            : visuals.characterAnimation;
        FireChampionCharacterAnimationState state = SelectState(player);
        int frame = SelectFrame(player, state, phase, groundY, tuning, swing);
        return new FireChampionCharacterAnimationFrame
        {
            state = state,
            frameIndex = frame,
            uv = FrameRect(state, frame)
        };
    }

    public static FireChampionCharacterAnimationState SelectState(PlayerActor player)
    {
        if (player == null)
        {
            return FireChampionCharacterAnimationState.Idle;
        }

        if (player.swingTimer > 0.0f)
        {
            return FireChampionCharacterAnimationState.Swing;
        }

        if (!player.grounded)
        {
            return FireChampionCharacterAnimationState.Airborne;
        }

        return player.visualMoveDirection == 0
            ? FireChampionCharacterAnimationState.Idle
            : FireChampionCharacterAnimationState.Footwork;
    }

    public static int SelectFrame(
        PlayerActor player,
        FireChampionCharacterAnimationState state,
        float phase,
        float groundY,
        BalanceCharacterAnimationTuning tuning,
        BalanceSwingTuning swing)
    {
        BalanceCharacterAnimationTuning safeTuning = tuning ?? new BalanceCharacterAnimationTuning();
        if (state == FireChampionCharacterAnimationState.Idle)
        {
            return LoopFrame(phase, safeTuning.idleFps);
        }

        if (state == FireChampionCharacterAnimationState.Footwork)
        {
            return LoopFrame(phase, safeTuning.footworkFps);
        }

        if (state == FireChampionCharacterAnimationState.Airborne)
        {
            if (player == null)
            {
                return 0;
            }

            if (player.vy > safeTuning.apexVelocity && player.y <= groundY + safeTuning.takeoffHeight)
            {
                return 0;
            }

            if (player.vy > safeTuning.apexVelocity)
            {
                return 1;
            }

            return player.vy >= safeTuning.fallVelocity ? 2 : 3;
        }

        float duration = swing == null ? 0.0f : swing.swingPoseTimer;
        if (duration <= 0.0f || player == null)
        {
            return 0;
        }

        float progress = 1.0f - Mathf.Clamp01(player.swingTimer / duration);
        return Mathf.Clamp(
            Mathf.FloorToInt(progress * FireChampionCharacterAnimationAssets.Columns),
            0,
            FireChampionCharacterAnimationAssets.Columns - 1);
    }

    public static Rect FrameRect(FireChampionCharacterAnimationState state, int frameIndex)
    {
        int row = Mathf.Clamp((int)state, 0, FireChampionCharacterAnimationAssets.Rows - 1);
        int column = Mathf.Clamp(frameIndex, 0, FireChampionCharacterAnimationAssets.Columns - 1);
        float width = 1.0f / FireChampionCharacterAnimationAssets.Columns;
        float height = 1.0f / FireChampionCharacterAnimationAssets.Rows;
        return new Rect(
            column * width,
            1.0f - (row + 1) * height,
            width,
            height);
    }

    public static Rect FootAnchoredRect(Vector2 foot, float size)
    {
        float safeSize = Mathf.Max(1.0f, size);
        float anchorX = FireChampionCharacterAnimationAssets.FootAnchor.x / FireChampionCharacterAnimationAssets.CellSize;
        float anchorY = FireChampionCharacterAnimationAssets.FootAnchor.y / FireChampionCharacterAnimationAssets.CellSize;
        return new Rect(
            foot.x - safeSize * anchorX,
            foot.y - safeSize * anchorY,
            safeSize,
            safeSize);
    }

    private static int LoopFrame(float phase, float fps)
    {
        float safePhase = float.IsNaN(phase) || float.IsInfinity(phase) ? 0.0f : Mathf.Max(0.0f, phase);
        float safeFps = float.IsNaN(fps) || float.IsInfinity(fps) ? 1.0f : Mathf.Max(0.01f, fps);
        return Mathf.FloorToInt(safePhase * safeFps) % FireChampionCharacterAnimationAssets.Columns;
    }
}
