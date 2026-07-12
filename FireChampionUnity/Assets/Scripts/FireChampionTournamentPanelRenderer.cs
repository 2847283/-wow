using UnityEngine;

public struct FireChampionTournamentPanelContext
{
    public Texture2D pixel;
    public FireChampionPlayingOverlayLayout layout;
    public Vector2 scroll;
    public int currentRound;
    public ProfileData profile;
}

public struct FireChampionTournamentPanelResult
{
    public Vector2 scroll;
}

public static class FireChampionTournamentPanelRenderer
{
    private static readonly Color Panel = new Color(0.02f, 0.02f, 0.025f, 0.86f);

    public static FireChampionTournamentPanelResult Draw(FireChampionTournamentPanelContext context)
    {
        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.tournamentPanel.x,
            context.layout.tournamentPanel.y,
            context.layout.tournamentPanel.width,
            context.layout.tournamentPanel.height,
            Panel);

        FireChampionTournamentPanelResult result = new FireChampionTournamentPanelResult
        {
            scroll = context.scroll
        };

        GUILayout.BeginArea(context.layout.tournamentContent);
        result.scroll = GUILayout.BeginScrollView(result.scroll, false, true);
        GUILayout.Label("<b>" + HeaderText(context.currentRound) + "</b>");
        GUILayout.Label(OpponentLine(context.currentRound));
        GUILayout.Label("<size=14>" + ScoutingLine(context.currentRound) + "</size>");
        GUILayout.Space(5);
        GUILayout.Label("<size=14>赛程与奖励（只记录荣誉/外观，不加属性）</size>");
        for (int i = 0; i < TournamentProgression.RoundCount; i++)
        {
            GUILayout.Label("<size=14>" + BracketLine(i, context.currentRound) + "</size>");
        }

        GUILayout.Label("<size=14>" + HistoryLine(context.profile) + "</size>");
        GUILayout.EndScrollView();
        GUILayout.EndArea();
        return result;
    }

    public static string HeaderText(int currentRound)
    {
        return "锦标赛 · " + TournamentProgression.RoundLabel(currentRound);
    }

    public static string OpponentLine(int currentRound)
    {
        TournamentOpponent opponent = TournamentProgression.OpponentForRound(currentRound);
        return "对手: " + opponent.displayName + "  难度 " + Mathf.RoundToInt(opponent.difficulty * 100) + "%";
    }

    public static string ScoutingLine(int currentRound)
    {
        return TournamentProgression.OpponentForRound(currentRound).scoutingReport;
    }

    public static string BracketLine(int round, int currentRound)
    {
        TournamentOpponent opponent = TournamentProgression.OpponentForRound(round);
        string state = round < currentRound ? "已晋级" : (round == currentRound ? "当前" : "待挑战");
        return state + " · " + opponent.roundName + " · " + opponent.displayName + " · " + TournamentProgression.RewardTextForRound(round);
    }

    public static string HistoryLine(ProfileData profile)
    {
        ProfileData safe = profile ?? new ProfileData();
        return "历史: 开赛 " + safe.tournamentRunsStarted + " · 过关 " + safe.tournamentRoundsWon + " · 奖牌 " + safe.tournamentMedals;
    }
}
