using UnityEngine;

public struct FireChampionHudRenderContext
{
    public Texture2D pixel;
    public Texture2D discTexture;
    public BalanceGameplay gameplay;
    public CharacterConfig[] roster;
    public CourtConfig[] courts;
    public RulesetConfig rules;
    public PlayerActor leftPlayer;
    public PlayerActor rightPlayer;
    public GameMode mode;
    public int selectedCourt;
    public int leftScore;
    public int rightScore;
    public int leftGames;
    public int rightGames;
    public float courtPhase;
    public bool highContrast;
    public string leftDisplayName;
    public string rightDisplayName;
    public string modeName;
    public string tournamentSuffix;
    public string networkStatus;
    public Color leftAccent;
    public Color rightAccent;
}

public struct FireChampionHudLayout
{
    public Rect scorePanel;
    public Rect leftEnergyPanel;
    public Rect rightEnergyPanel;
    public Rect networkLabel;
    public bool narrowHud;
}

public static class FireChampionHudRenderer
{
    private const float ScorePanelWidth = 560.0f;
    private const float ScorePanelHeight = 84.0f;
    private const float ScorePanelTop = 14.0f;
    private const float EnergyPanelWidth = 208.0f;
    private const float EnergyPanelHeight = 56.0f;
    private const float EnergyPanelInset = 38.0f;
    private const float WideEnergyTop = 32.0f;
    private const float NarrowEnergyTop = 108.0f;
    private const float NarrowHudWidth = 1120.0f;
    private const float EnergyContentLeft = 10.0f;
    private const float EnergyContentRight = 20.0f;
    private const float EnergyTitleTop = 1.0f;
    private const float EnergyTitleHeight = 30.0f;
    private const float EnergySegmentTop = 36.0f;
    private const float EnergySegmentHeight = 12.0f;
    private const float EnergySegmentGap = 8.0f;

    public static FireChampionHudLayout Layout(float screenWidth)
    {
        FireChampionHudLayout layout = new FireChampionHudLayout();
        layout.narrowHud = screenWidth < NarrowHudWidth;
        layout.scorePanel = new Rect(screenWidth * 0.5f - ScorePanelWidth * 0.5f, ScorePanelTop, ScorePanelWidth, ScorePanelHeight);
        float energyY = layout.narrowHud ? NarrowEnergyTop : WideEnergyTop;
        layout.leftEnergyPanel = new Rect(EnergyPanelInset, energyY, EnergyPanelWidth, EnergyPanelHeight);
        layout.rightEnergyPanel = new Rect(screenWidth - EnergyPanelInset - EnergyPanelWidth, energyY, EnergyPanelWidth, EnergyPanelHeight);
        layout.networkLabel = new Rect(screenWidth - 350.0f, 10.0f, 330.0f, 24.0f);
        return layout;
    }

    public static Rect EnergyTitleRect(Rect panelRect)
    {
        return new Rect(
            panelRect.x + EnergyContentLeft,
            panelRect.y + EnergyTitleTop,
            panelRect.width - EnergyContentLeft - EnergyContentRight,
            EnergyTitleHeight);
    }

    public static Rect PlayerNameRect(Rect scorePanel, bool leftSide)
    {
        return new Rect(
            scorePanel.x + (leftSide ? 22.0f : 368.0f),
            scorePanel.y + 5.0f,
            170.0f,
            38.0f);
    }

    public static Rect ScoreTextRect(Rect scorePanel)
    {
        return new Rect(scorePanel.x + 206.0f, scorePanel.y + 1.0f, 150.0f, 42.0f);
    }

    public static Rect ModeTextRect(Rect scorePanel)
    {
        return new Rect(scorePanel.x + 112.0f, scorePanel.y + 43.0f, 336.0f, 30.0f);
    }

    public static Rect EnergySegmentBandRect(Rect panelRect)
    {
        return new Rect(
            panelRect.x + EnergyContentLeft,
            panelRect.y + EnergySegmentTop,
            panelRect.width - EnergyContentLeft - EnergyContentRight,
            EnergySegmentHeight);
    }

    public static Rect EnergySegmentRect(Rect panelRect, int index, int segmentCount)
    {
        int safeCount = Mathf.Max(1, segmentCount);
        int safeIndex = Mathf.Clamp(index, 0, safeCount - 1);
        Rect band = EnergySegmentBandRect(panelRect);
        float width = (band.width - EnergySegmentGap * (safeCount - 1)) / safeCount;
        return new Rect(
            band.x + safeIndex * (width + EnergySegmentGap),
            band.y,
            width,
            band.height);
    }

    public static void DrawHud(FireChampionHudRenderContext context)
    {
        Color panel = context.highContrast ? new Color(0, 0, 0, 0.92f) : new Color(0.015f, 0.017f, 0.022f, 0.76f);
        FireChampionHudLayout layout = Layout(Screen.width);
        float boardX = layout.scorePanel.x;
        Color courtAccent = SafeCourtAccent(context);
        DrawRect(context, new Rect(boardX + 8, layout.scorePanel.y + 6, layout.scorePanel.width, layout.scorePanel.height), new Color(0, 0, 0, 0.24f));
        DrawPanel(context, layout.scorePanel.x, layout.scorePanel.y, layout.scorePanel.width, layout.scorePanel.height, panel);
        DrawRectOutline(context, layout.scorePanel, 2, new Color(courtAccent.r, courtAccent.g, courtAccent.b, 0.46f));
        DrawRect(context, new Rect(layout.scorePanel.x, layout.scorePanel.y, 116, 4), context.leftAccent);
        DrawRect(context, new Rect(layout.scorePanel.xMax - 116, layout.scorePanel.y, 116, 4), context.rightAccent);

        string setText = context.rules.bestOf > 1 ? " 局 " + context.leftGames + ":" + context.rightGames : "";
        DrawHudLabel(
            PlayerNameRect(layout.scorePanel, true),
            "<b>" + SafeText(context.leftDisplayName, "P1") + "</b>  " + SafeRosterCode(context, context.leftPlayer),
            TextAnchor.MiddleLeft);
        DrawHudLabel(
            PlayerNameRect(layout.scorePanel, false),
            "<b>" + SafeText(context.rightDisplayName, "P2") + "</b>  " + SafeRosterCode(context, context.rightPlayer),
            TextAnchor.MiddleLeft);
        DrawHudLabel(
            ScoreTextRect(layout.scorePanel),
            "<size=29><b>" + context.leftScore + "  :  " + context.rightScore + "</b></size>",
            TextAnchor.MiddleCenter);
        DrawHudLabel(
            ModeTextRect(layout.scorePanel),
            SafeText(context.modeName, "比赛") + SafeText(context.tournamentSuffix, "") + " · " + SafeCourtName(context) + setText + " · ESC 暂停",
            TextAnchor.MiddleCenter);

        DrawEnergyBar(context, layout.leftEnergyPanel, context.leftPlayer, context.leftAccent);
        DrawEnergyBar(context, layout.rightEnergyPanel, context.rightPlayer, context.rightAccent);

        if (!layout.narrowHud && (context.mode == GameMode.NetworkHost || context.mode == GameMode.NetworkClient))
        {
            DrawHudLabel(layout.networkLabel, "网络: " + SafeText(context.networkStatus, "未连接"), TextAnchor.MiddleRight);
        }
    }

    public static void DrawEnergyBar(FireChampionHudRenderContext context, float x, float y, PlayerActor player, Color accent)
    {
        DrawEnergyBar(context, new Rect(x, y, EnergyPanelWidth, EnergyPanelHeight), player, accent);
    }

    private static void DrawEnergyBar(FireChampionHudRenderContext context, Rect panelRect, PlayerActor player, Color accent)
    {
        Color panel = context.highContrast ? new Color(0, 0, 0, 0.88f) : new Color(0.015f, 0.017f, 0.022f, 0.66f);
        float x = panelRect.x;
        float y = panelRect.y;
        DrawRect(context, new Rect(x + 4, y + 5, panelRect.width, panelRect.height), new Color(0, 0, 0, 0.22f));
        DrawPanel(context, x, y, panelRect.width, panelRect.height, panel);
        DrawHudLabel(EnergyTitleRect(panelRect), "<size=14><b>" + SafeRosterCode(context, player) + "</b> 能量</size>", TextAnchor.MiddleLeft);

        int segmentCount = Mathf.Max(1, Mathf.RoundToInt(context.gameplay.energy.maxEnergy));
        for (int i = 0; i < segmentCount; i++)
        {
            Rect segment = EnergySegmentRect(panelRect, i, segmentCount);
            DrawCapsule(context, new Vector2(segment.x + 6, segment.center.y), new Vector2(segment.xMax - 6, segment.center.y), 12, new Color(1, 1, 1, 0.18f));
            float fill = Mathf.Clamp01(player.energy - i);
            if (fill > 0)
            {
                float fillEnd = Mathf.Lerp(segment.x + 6, segment.xMax - 6, fill);
                DrawCapsule(context, new Vector2(segment.x + 6, segment.center.y), new Vector2(fillEnd, segment.center.y), 12, accent);
            }
        }

        if (player.energy >= context.gameplay.energy.skillCost)
        {
            Rect firstSegment = EnergySegmentRect(panelRect, 0, segmentCount);
            DrawRectOutline(
                context,
                new Rect(firstSegment.x - 2, firstSegment.y - 2, firstSegment.width + 4, firstSegment.height + 4),
                1.5f,
                new Color(accent.r, accent.g, accent.b, 0.55f));
        }

        if (player.energy >= context.gameplay.energy.ultimateCost)
        {
            float pulse = 0.55f + Mathf.Sin(context.courtPhase * 8.0f) * 0.25f;
            Rect band = EnergySegmentBandRect(panelRect);
            DrawRectOutline(context, new Rect(band.x - 3, band.y - 3, band.width + 6, band.height + 6), 2, new Color(accent.r, accent.g, accent.b, pulse));
            DrawEllipse(context, new Vector2(panelRect.xMax - 13, band.center.y), 12, 12, new Color(accent.r, accent.g, accent.b, 0.34f));
        }
    }

    private static string SafeRosterCode(FireChampionHudRenderContext context, PlayerActor player)
    {
        if (context.roster == null || context.roster.Length == 0)
        {
            return "ROLE";
        }

        int index = Mathf.Clamp(player.characterIndex, 0, context.roster.Length - 1);
        return SafeText(context.roster[index].code, "ROLE");
    }

    private static string SafeCourtName(FireChampionHudRenderContext context)
    {
        if (context.courts == null || context.courts.Length == 0)
        {
            return "球场";
        }

        int index = Mathf.Clamp(context.selectedCourt, 0, context.courts.Length - 1);
        return SafeText(context.courts[index].name, "球场");
    }

    private static Color SafeCourtAccent(FireChampionHudRenderContext context)
    {
        if (context.courts == null || context.courts.Length == 0)
        {
            return Color.white;
        }

        int index = Mathf.Clamp(context.selectedCourt, 0, context.courts.Length - 1);
        return context.courts[index].accent;
    }

    private static string SafeText(string value, string fallback)
    {
        return string.IsNullOrEmpty(value) ? fallback : value;
    }

    private static void DrawHudLabel(Rect rect, string text, TextAnchor alignment)
    {
        GUIStyle style = GUI.skin.label;
        TextAnchor previousAlignment = style.alignment;
        TextClipping previousClipping = style.clipping;
        bool previousWordWrap = style.wordWrap;
        style.alignment = alignment;
        style.clipping = TextClipping.Clip;
        style.wordWrap = false;
        GUI.Label(rect, text, style);
        style.alignment = previousAlignment;
        style.clipping = previousClipping;
        style.wordWrap = previousWordWrap;
    }

    private static void DrawPanel(FireChampionHudRenderContext context, float x, float y, float w, float h, Color color)
    {
        FireChampionGuiDrawing.DrawPanel(context.pixel, x, y, w, h, color);
    }

    private static void DrawRect(FireChampionHudRenderContext context, Rect rect, Color color)
    {
        FireChampionGuiDrawing.DrawRect(context.pixel, rect, color);
    }

    private static void DrawEllipse(FireChampionHudRenderContext context, Vector2 center, float radiusX, float radiusY, Color color)
    {
        FireChampionGuiDrawing.DrawEllipse(context.discTexture, center, radiusX, radiusY, color);
    }

    private static void DrawCapsule(FireChampionHudRenderContext context, Vector2 a, Vector2 b, float width, Color color)
    {
        FireChampionGuiDrawing.DrawCapsule(context.pixel, context.discTexture, a, b, width, color);
    }

    private static void DrawRectOutline(FireChampionHudRenderContext context, Rect rect, float width, Color color)
    {
        FireChampionGuiDrawing.DrawRectOutline(context.pixel, rect, width, color);
    }
}
