using UnityEngine;

public static class FireChampionCourtCollision
{
    public static bool CrossedNetTooLow(Vector2 oldPosition, Vector2 newPosition, float netHeight)
    {
        float horizontalDelta = newPosition.x - oldPosition.x;
        if (Mathf.Abs(horizontalDelta) <= 0.0001f)
        {
            return false;
        }

        bool crossedCenter = (oldPosition.x <= 0.0f && newPosition.x >= 0.0f)
            || (oldPosition.x >= 0.0f && newPosition.x <= 0.0f);
        if (!crossedCenter)
        {
            return false;
        }

        float t = Mathf.Clamp01(-oldPosition.x / horizontalDelta);
        float crossingHeight = Mathf.Lerp(oldPosition.y, newPosition.y, t);
        return crossingHeight <= netHeight;
    }
}
