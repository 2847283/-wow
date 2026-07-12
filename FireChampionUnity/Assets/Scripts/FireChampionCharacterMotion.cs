using UnityEngine;

public struct FireChampionCharacterMotionPose
{
    public Vector2 offset;
    public Vector2 scale;
    public float rotationDegrees;
    public float shadowScale;
    public float shadowAlpha;

    public bool IsFinite
    {
        get
        {
            return IsFiniteValue(offset.x) &&
                   IsFiniteValue(offset.y) &&
                   IsFiniteValue(scale.x) &&
                   IsFiniteValue(scale.y) &&
                   IsFiniteValue(rotationDegrees) &&
                   IsFiniteValue(shadowScale) &&
                   IsFiniteValue(shadowAlpha);
        }
    }

    private static bool IsFiniteValue(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }
}

public static class FireChampionCharacterMotion
{
    public static FireChampionCharacterMotionPose Evaluate(
        PlayerActor player,
        float phase,
        float groundY,
        BalanceVisualTuning visuals,
        BalanceSwingTuning swing)
    {
        FireChampionCharacterMotionPose pose = new FireChampionCharacterMotionPose
        {
            scale = Vector2.one,
            shadowScale = 1.0f,
            shadowAlpha = visuals == null ? 0.34f : visuals.playerShadowAlpha
        };

        if (player == null || visuals == null)
        {
            return pose;
        }

        float facing = player.facing >= 0 ? 1.0f : -1.0f;
        float swingDuration = swing == null ? 0.0f : swing.swingPoseTimer;
        float swingAmount = swingDuration > 0.0f
            ? Mathf.Clamp01(player.swingTimer / swingDuration)
            : 0.0f;

        if (player.grounded)
        {
            float sidePhase = player.side == Side.Left ? 0.0f : Mathf.PI;
            float idleWeight = 1.0f - swingAmount;
            pose.offset.y = Mathf.Sin(phase * visuals.idleBobFrequency + sidePhase) *
                            visuals.idleBobPixels *
                            idleWeight;
        }
        else
        {
            float vertical = Mathf.Clamp(
                player.vy / Mathf.Max(0.01f, visuals.airborneFullTiltVelocity),
                -1.0f,
                1.0f);
            pose.scale.x *= visuals.airborneScaleX;
            pose.scale.y *= visuals.airborneScaleY;
            pose.rotationDegrees -= facing * vertical * visuals.airborneTiltDegrees;
        }

        if (swingAmount > 0.0f)
        {
            pose.offset.x += facing * visuals.swingForwardPixels * swingAmount;
            pose.scale.x *= Mathf.Lerp(1.0f, visuals.swingScaleX, swingAmount);
            pose.scale.y *= Mathf.Lerp(1.0f, visuals.swingScaleY, swingAmount);
            pose.rotationDegrees -= facing * visuals.swingLeanDegrees * swingAmount;
        }

        if (player.skillTimer > 0.0f || player.ultimateTimer > 0.0f)
        {
            float pulse = (Mathf.Sin(phase * visuals.skillPulseFrequency) + 1.0f) * 0.5f;
            float pulseScale = 1.0f + pulse * visuals.skillPulseScale;
            pose.scale *= pulseScale;
        }

        float height = Mathf.Max(0.0f, player.y - groundY);
        float shadowHeight = Mathf.Max(0.01f, visuals.shadowFullHeight);
        float shadowT = Mathf.Clamp01(height / shadowHeight);
        pose.shadowScale = Mathf.Lerp(1.0f, visuals.shadowMinScale, shadowT);
        pose.shadowAlpha = visuals.playerShadowAlpha *
                           Mathf.Lerp(1.0f, visuals.shadowAirAlphaMultiplier, shadowT);
        return pose;
    }

    public static Matrix4x4 BuildGuiMatrix(
        Matrix4x4 baseMatrix,
        Vector2 pivot,
        FireChampionCharacterMotionPose pose)
    {
        Matrix4x4 translateToPose = Matrix4x4.Translate(
            new Vector3(pivot.x + pose.offset.x, pivot.y + pose.offset.y, 0.0f));
        Matrix4x4 rotate = Matrix4x4.Rotate(Quaternion.Euler(0.0f, 0.0f, pose.rotationDegrees));
        Matrix4x4 scale = Matrix4x4.Scale(new Vector3(pose.scale.x, pose.scale.y, 1.0f));
        Matrix4x4 translateFromPivot = Matrix4x4.Translate(new Vector3(-pivot.x, -pivot.y, 0.0f));
        return baseMatrix * translateToPose * rotate * scale * translateFromPivot;
    }
}
