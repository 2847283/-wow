using UnityEngine;

public enum FireChampionSummaryAction
{
    None,
    NextTournamentMatch,
    RestartTournament,
    NetworkMenu,
    Rematch,
    MainMenu
}

public struct FireChampionSummaryRenderContext
{
    public Texture2D pixel;
    public FireChampionPlayingOverlayLayout layout;
    public string summaryTitle;
    public string summaryDetails;
    public MatchStats stats;
    public GameMode mode;
    public bool lastMatchPlayerWon;
    public bool tournamentComplete;
}

public static class FireChampionSummaryRenderer
{
    private static readonly Color SummaryPanel = new Color(0.02f, 0.02f, 0.025f, 0.95f);
    private static readonly Color SummaryBackdrop = new Color(0f, 0f, 0f, 0.62f);
    private static readonly Color SummaryWinTint = new Color(0.12f, 0.22f, 0.12f, 0.20f);
    private static readonly Color SummaryLossTint = new Color(0.22f, 0.09f, 0.08f, 0.20f);

    public static void DrawBackdrop(Texture2D pixel, bool playerWon)
    {
        Rect fullScreen = new Rect(0, 0, Screen.width, Screen.height);
        FireChampionGuiDrawing.DrawRect(pixel, fullScreen, SummaryBackdrop);
        FireChampionGuiDrawing.DrawRect(pixel, fullScreen, playerWon ? SummaryWinTint : SummaryLossTint);

        float bandHeight = Mathf.Clamp(Screen.height * 0.16f, 72.0f, 150.0f);
        FireChampionGuiDrawing.DrawRect(pixel, new Rect(0, 0, Screen.width, bandHeight), new Color(0f, 0f, 0f, 0.22f));
        FireChampionGuiDrawing.DrawRect(pixel, new Rect(0, Screen.height - bandHeight, Screen.width, bandHeight), new Color(0f, 0f, 0f, 0.26f));
    }

    public static FireChampionSummaryAction Draw(FireChampionSummaryRenderContext context)
    {
        DrawPanel(context.pixel, context.layout.summaryPanel, SummaryPanel);
        GUILayout.BeginArea(context.layout.summaryContent);
        GUILayout.Label("<size=28><b>" + SafeText(context.summaryTitle, "比赛结束") + "</b></size>");
        GUILayout.Label(SafeText(context.summaryDetails, ""));
        GUILayout.Space(8);
        GUILayout.Label(LongestRallyLine(context.stats));
        GUILayout.Label(ScoreQualityLine(context.stats));
        GUILayout.Label(SkillServeLine(context.stats));
        GUILayout.Space(10);

        FireChampionSummaryAction action = DrawPrimaryAction(context);
        if (GUILayout.Button("返回主菜单", GUILayout.Height(34)))
        {
            action = FireChampionSummaryAction.MainMenu;
        }

        GUILayout.EndArea();
        return action;
    }

    public static FireChampionSummaryAction PrimaryActionForState(GameMode mode, bool lastMatchPlayerWon, bool tournamentComplete)
    {
        if (mode == GameMode.Tournament && lastMatchPlayerWon && !tournamentComplete)
        {
            return FireChampionSummaryAction.NextTournamentMatch;
        }

        if (mode == GameMode.Tournament)
        {
            return FireChampionSummaryAction.RestartTournament;
        }

        if (mode == GameMode.NetworkClient)
        {
            return FireChampionSummaryAction.NetworkMenu;
        }

        return FireChampionSummaryAction.Rematch;
    }

    public static string PrimaryButtonLabel(FireChampionSummaryAction action)
    {
        if (action == FireChampionSummaryAction.NextTournamentMatch)
        {
            return "下一场";
        }

        if (action == FireChampionSummaryAction.RestartTournament)
        {
            return "重新开始锦标赛";
        }

        if (action == FireChampionSummaryAction.NetworkMenu)
        {
            return "返回网络菜单";
        }

        if (action == FireChampionSummaryAction.Rematch)
        {
            return "立即重赛";
        }

        return "";
    }

    public static string LongestRallyLine(MatchStats stats)
    {
        return "最长回合: " + SafeStats(stats).longestRally + " 拍";
    }

    public static string ScoreQualityLine(MatchStats stats)
    {
        MatchStats safeStats = SafeStats(stats);
        return "扣杀得分: " + safeStats.smashWinners + " · 失误: " + safeStats.errors;
    }

    public static string SkillServeLine(MatchStats stats)
    {
        MatchStats safeStats = SafeStats(stats);
        return "技能使用: " + safeStats.skillsUsed + " · 发球犯规: " + safeStats.serveFaults;
    }

    private static FireChampionSummaryAction DrawPrimaryAction(FireChampionSummaryRenderContext context)
    {
        FireChampionSummaryAction action = PrimaryActionForState(context.mode, context.lastMatchPlayerWon, context.tournamentComplete);
        return GUILayout.Button(PrimaryButtonLabel(action), GUILayout.Height(36))
            ? action
            : FireChampionSummaryAction.None;
    }

    private static MatchStats SafeStats(MatchStats stats)
    {
        return stats ?? new MatchStats();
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
