using System;

public enum DirectIpConnectionPhase
{
    Idle,
    Waiting,
    Connected,
    Disconnected
}

public static class FireChampionNetworkHealth
{
    public static bool HasTimedOut(
        DateTime connectedUtc,
        DateTime lastReceivedUtc,
        DateTime nowUtc,
        TimeSpan timeout)
    {
        DateTime anchor = lastReceivedUtc == DateTime.MinValue ? connectedUtc : lastReceivedUtc;
        return anchor != DateTime.MinValue
            && timeout > TimeSpan.Zero
            && nowUtc >= anchor
            && nowUtc - anchor >= timeout;
    }

    public static string TimeoutStatus(TimeSpan timeout)
    {
        int seconds = Math.Max(1, (int)Math.Ceiling(timeout.TotalSeconds));
        return "联机超时：超过 " + seconds + " 秒未收到有效数据，可返回菜单重连。";
    }
}
