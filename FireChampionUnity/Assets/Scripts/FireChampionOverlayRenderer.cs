using UnityEngine;

public enum FireChampionNetworkWaitingAction
{
    None,
    Cancel
}

public enum FireChampionPauseAction
{
    None,
    Resume,
    RestartMatch,
    MainMenu
}

public static class FireChampionOverlayRenderer
{
    public const float NetworkWaitingMinimumContentHeight = 224.0f;

    private static readonly Color Panel = new Color(0.02f, 0.02f, 0.025f, 0.94f);
    private static readonly Color BannerPanel = new Color(0f, 0f, 0f, 0.74f);

    public static void DrawBanner(Texture2D pixel, FireChampionPlayingOverlayLayout layout, string banner)
    {
        DrawPanel(pixel, layout.bannerPanel, BannerPanel);
        GUI.Label(layout.bannerLabel, "<color=white><b>" + SafeText(banner, "") + "</b></color>");
    }

    public static FireChampionNetworkWaitingAction DrawNetworkWaiting(
        Texture2D pixel,
        FireChampionPlayingOverlayLayout layout,
        DirectIpConnectionPhase phase,
        string status,
        string diagnostics)
    {
        DrawPanel(pixel, layout.networkWaitingPanel, Panel);
        GUILayout.BeginArea(layout.networkWaitingContent);
        GUILayout.Label("<size=22><b>" + NetworkWaitingTitle(phase) + "</b></size>", GUILayout.Height(32.0f));
        GUILayout.Label(SafeText(status, "等待连接..."), GUILayout.Height(34.0f));
        GUILayout.Label("<size=13>" + SafeText(diagnostics, "") + "</size>", GUILayout.Height(110.0f));
        GUILayout.Space(8.0f);
        FireChampionNetworkWaitingAction action = GUILayout.Button(NetworkWaitingButtonLabel(phase), GUILayout.Height(34.0f))
            ? FireChampionNetworkWaitingAction.Cancel
            : FireChampionNetworkWaitingAction.None;
        GUILayout.EndArea();
        return action;
    }

    public static string NetworkWaitingTitle(DirectIpConnectionPhase phase)
    {
        return phase == DirectIpConnectionPhase.Disconnected
            ? "联机连接已中断"
            : "等待联机连接";
    }

    public static string NetworkWaitingButtonLabel(DirectIpConnectionPhase phase)
    {
        return phase == DirectIpConnectionPhase.Disconnected
            ? "返回联机菜单并重连"
            : "取消并返回联机菜单";
    }

    public static FireChampionPauseAction DrawPause(Texture2D pixel, FireChampionPlayingOverlayLayout layout)
    {
        DrawPanel(pixel, layout.pausePanel, Panel);
        GUILayout.BeginArea(layout.pauseContent);
        GUILayout.Label("<size=26><b>暂停</b></size>");
        FireChampionPauseAction action = FireChampionPauseAction.None;
        if (GUILayout.Button("继续"))
        {
            action = FireChampionPauseAction.Resume;
        }
        else if (GUILayout.Button("重新开始本场"))
        {
            action = FireChampionPauseAction.RestartMatch;
        }
        else if (GUILayout.Button("返回主菜单"))
        {
            action = FireChampionPauseAction.MainMenu;
        }

        GUILayout.EndArea();
        return action;
    }

    private static string SafeText(string value, string fallback)
    {
        return string.IsNullOrEmpty(value) ? fallback : value;
    }

    private static void DrawPanel(Texture2D pixel, Rect rect, Color color)
    {
        FireChampionGuiDrawing.DrawPanel(pixel, rect.x, rect.y, rect.width, rect.height, color);
    }
}
