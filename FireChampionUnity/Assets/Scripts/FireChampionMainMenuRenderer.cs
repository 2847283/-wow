using System.Globalization;
using UnityEngine;

public enum FireChampionMainMenuAction
{
    None,
    SelectLeftCharacter,
    SelectRightCharacter,
    SelectLeftCosmetic,
    SelectRightCosmetic,
    SelectCourt,
    QuickAi,
    LocalPvp,
    Network,
    ResumeTournament,
    RequestTournamentRestart,
    ConfirmTournamentRestart,
    CancelTournamentRestart,
    NewTournament,
    Practice,
    Tutorial,
    Settings,
    Quit
}

public struct FireChampionMainMenuContext
{
    public Texture2D pixel;
    public FireChampionMenuLayout layout;
    public Vector2 scroll;
    public Vector2 infoScroll;
    public FireChampionUiAssets uiAssets;
    public ProfileData profile;
    public CharacterConfig[] roster;
    public CourtConfig[] courts;
    public CosmeticConfig[] cosmetics;
    public BalanceUiThemeTuning uiTheme;
    public bool highContrast;
    public bool showAbilitiesInPvp;
    public bool showCourtRulesInPvp;
    public bool confirmTournamentRestart;
    public string dataDirectory;
    public string lastStatus;
}

public struct FireChampionMainMenuResult
{
    public Vector2 scroll;
    public Vector2 infoScroll;
    public bool showAbilitiesInPvp;
    public bool showCourtRulesInPvp;
    public FireChampionMainMenuAction action;
}

public static class FireChampionMainMenuRenderer
{
    private static readonly Color MainPanel = new Color(0.03f, 0.035f, 0.04f, 0.94f);

    public static FireChampionMainMenuResult Draw(FireChampionMainMenuContext context)
    {
        ProfileData profile = context.profile ?? new ProfileData();
        FireChampionMainMenuResult result = new FireChampionMainMenuResult
        {
            scroll = context.scroll,
            infoScroll = context.infoScroll,
            showAbilitiesInPvp = context.showAbilitiesInPvp,
            showCourtRulesInPvp = context.showCourtRulesInPvp,
            action = FireChampionMainMenuAction.None
        };

        DrawMainPanel(context, profile, ref result);
        DrawInfoCard(context, profile, ref result);
        return result;
    }

    public static string CharacterButtonText(CharacterConfig cfg)
    {
        if (cfg == null)
        {
            return "未知角色";
        }

        return SafeText(cfg.code, "ROLE") + " · " + SafeText(cfg.displayName, "未命名") + "（" + SafeText(cfg.role, "定位未定") + "）";
    }

    public static string CosmeticButtonText(CosmeticConfig[] cosmetics, int index)
    {
        if (cosmetics == null || cosmetics.Length == 0)
        {
            return "默认外观";
        }

        CosmeticConfig cfg = cosmetics[Mathf.Clamp(index, 0, cosmetics.Length - 1)];
        if (cfg == null)
        {
            return "默认外观";
        }

        return string.IsNullOrEmpty(cfg.unlockLabel) ? SafeText(cfg.displayName, "默认外观") : SafeText(cfg.displayName, "默认外观") + " · " + cfg.unlockLabel;
    }

    public static string ArchiveLine(string dataDirectory)
    {
        return "存档: " + SafeText(dataDirectory, "未知");
    }

    public static string ArchiveStatusLine(string lastStatus)
    {
        return "存档状态: " + SafeText(lastStatus, "暂无状态");
    }

    public static string ProfileSummaryLine(ProfileData profile)
    {
        ProfileData safe = profile ?? new ProfileData();
        return "昵称: " + SafeText(safe.nickname, "Player") + " · 胜场: " + safe.totalWins + " · 徽章: " + safe.badges;
    }

    public static float Ability01(float value, float min, float max)
    {
        if (max <= min)
        {
            return 0.0f;
        }

        return Mathf.Clamp01((value - min) / (max - min));
    }

    private static void DrawMainPanel(FireChampionMainMenuContext context, ProfileData profile, ref FireChampionMainMenuResult result)
    {
        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.mainPanel.x,
            context.layout.mainPanel.y,
            context.layout.mainPanel.width,
            context.layout.mainPanel.height,
            MainPanel);

        float headerHeight = Mathf.Clamp(context.layout.mainContent.height * 0.34f, 128.0f, 168.0f);
        const float headerGap = 8.0f;
        Rect headerRect = new Rect(context.layout.mainContent.x, context.layout.mainContent.y, context.layout.mainContent.width, headerHeight);
        Rect menuScrollRect = new Rect(
            context.layout.mainContent.x,
            headerRect.yMax + headerGap,
            context.layout.mainContent.width,
            Mathf.Max(96.0f, context.layout.mainContent.height - headerHeight - headerGap));

        DrawHeader(context.uiAssets, headerRect);

        GUILayout.BeginArea(menuScrollRect);
        result.scroll = GUILayout.BeginScrollView(result.scroll, false, true, GUIStyle.none, GUI.skin.verticalScrollbar);
        GUILayout.Space(10);

        GUILayout.Label("<b>开始比赛</b>");
        DrawModeButtons(profile, context.confirmTournamentRestart, ref result);
        GUILayout.Space(12);

        GUILayout.Label("<b>角色与球场</b>");
        if (GUILayout.Button("P1 角色: " + CharacterButtonText(SelectedCharacter(context.roster, profile.selectedLeftCharacter))))
        {
            result.action = FireChampionMainMenuAction.SelectLeftCharacter;
        }

        if (GUILayout.Button("P2/AI 角色: " + CharacterButtonText(SelectedCharacter(context.roster, profile.selectedRightCharacter))))
        {
            result.action = FireChampionMainMenuAction.SelectRightCharacter;
        }

        DrawSelectedCharacterSummary("P1", SelectedCharacter(context.roster, profile.selectedLeftCharacter));
        DrawSelectedCharacterSummary("P2/AI", SelectedCharacter(context.roster, profile.selectedRightCharacter));
        GUILayout.Space(4);

        if (GUILayout.Button("P1 外观: " + CosmeticButtonText(context.cosmetics, profile.selectedLeftCosmetic)))
        {
            result.action = FireChampionMainMenuAction.SelectLeftCosmetic;
        }

        if (GUILayout.Button("P2/AI 外观: " + CosmeticButtonText(context.cosmetics, profile.selectedRightCosmetic)))
        {
            result.action = FireChampionMainMenuAction.SelectRightCosmetic;
        }

        CourtConfig court = SelectedCourt(context.courts, profile.selectedCourt);
        if (GUILayout.Button("球场: " + (court == null ? "未知球场" : court.name)))
        {
            result.action = FireChampionMainMenuAction.SelectCourt;
        }

        Texture2D courtBadge = context.uiAssets == null ? null : context.uiAssets.CourtBadge(profile.selectedCourt);
        if (courtBadge != null)
        {
            Rect courtBadgeRect = GUILayoutUtility.GetRect(188, 70, GUILayout.Width(188), GUILayout.Height(70));
            GUI.DrawTexture(courtBadgeRect, courtBadge, ScaleMode.ScaleToFit, true);
        }

        result.showAbilitiesInPvp = GUILayout.Toggle(result.showAbilitiesInPvp, "PVP 启用角色能力");
        result.showCourtRulesInPvp = GUILayout.Toggle(result.showCourtRulesInPvp, "PVP 启用场地扰动");
        GUILayout.Space(8);
        GUILayout.Label(ArchiveLine(context.dataDirectory));
        GUILayout.Label(ArchiveStatusLine(context.lastStatus));
        GUILayout.EndScrollView();
        GUILayout.EndArea();
    }

    private static void DrawHeader(FireChampionUiAssets uiAssets, Rect headerRect)
    {
        GUILayout.BeginArea(headerRect);
        if (uiAssets != null && uiAssets.Logo != null)
        {
            float logoWidth = Mathf.Min(300.0f, headerRect.width);
            float logoHeight = Mathf.Clamp(headerRect.height - 78.0f, 48.0f, 78.0f);
            Rect logoRect = GUILayoutUtility.GetRect(logoWidth, logoHeight, GUILayout.Width(logoWidth), GUILayout.Height(logoHeight));
            GUI.DrawTexture(logoRect, uiAssets.Logo, ScaleMode.ScaleToFit, true);
        }
        else
        {
            GUILayout.Space(10);
        }

        GUILayout.Label("<size=30><b>火柴冠军赛</b></size>");
        GUILayout.Label("轻竞技 1v1 羽毛球 · Unity 2D 原型");
        GUILayout.EndArea();
    }

    private static void DrawModeButtons(ProfileData profile, bool confirmTournamentRestart, ref FireChampionMainMenuResult result)
    {
        if (GUILayout.Button("快速比赛 vs AI", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.QuickAi;
        }

        if (GUILayout.Button("本地双人", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.LocalPvp;
        }

        if (GUILayout.Button("好友直连 / 局域网 IP", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.Network;
        }

        DrawTournamentButtons(profile, confirmTournamentRestart, ref result);

        if (GUILayout.Button("自由沙盒练习", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.Practice;
        }

        if (GUILayout.Button("交互教程", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.Tutorial;
        }

        if (GUILayout.Button("设置 / 键位 / 档案", GUILayout.Height(34)))
        {
            result.action = FireChampionMainMenuAction.Settings;
        }

        if (GUILayout.Button("退出", GUILayout.Height(30)))
        {
            result.action = FireChampionMainMenuAction.Quit;
        }
    }

    private static void DrawTournamentButtons(ProfileData profile, bool confirmTournamentRestart, ref FireChampionMainMenuResult result)
    {
        ProfileData safe = profile ?? new ProfileData();
        if (safe.HasActiveTournamentRun(TournamentProgression.RoundCount))
        {
            if (GUILayout.Button("继续火柴冠军赛 · " + TournamentProgression.RoundLabel(safe.CurrentTournamentRound(TournamentProgression.RoundCount)), GUILayout.Height(38)))
            {
                result.action = FireChampionMainMenuAction.ResumeTournament;
            }

            if (confirmTournamentRestart)
            {
                GUILayout.Label("<size=13>重新开始会覆盖当前锦标赛进度。</size>");
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("确认重开", GUILayout.Height(30)))
                {
                    result.action = FireChampionMainMenuAction.ConfirmTournamentRestart;
                }

                if (GUILayout.Button("取消", GUILayout.Height(30)))
                {
                    result.action = FireChampionMainMenuAction.CancelTournamentRestart;
                }

                GUILayout.EndHorizontal();
            }
            else if (GUILayout.Button("重新开始火柴冠军赛", GUILayout.Height(30)))
            {
                result.action = FireChampionMainMenuAction.RequestTournamentRestart;
            }
        }
        else if (GUILayout.Button("火柴冠军赛 · 锦标赛", GUILayout.Height(38)))
        {
            result.action = FireChampionMainMenuAction.NewTournament;
        }
    }

    private static void DrawInfoCard(FireChampionMainMenuContext context, ProfileData profile, ref FireChampionMainMenuResult result)
    {
        if (!context.layout.showInfoCard)
        {
            return;
        }

        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.infoPanel.x,
            context.layout.infoPanel.y,
            context.layout.infoPanel.width,
            context.layout.infoPanel.height,
            FireChampionGuiTheme.InfoPanelColor(context.uiTheme, context.highContrast));
        CharacterConfig selected = SelectedCharacter(context.roster, profile.selectedLeftCharacter);
        Color borderColor = selected == null
            ? FireChampionGuiTheme.AccentPrimaryColor(context.uiTheme)
            : selected.accent;
        FireChampionGuiDrawing.DrawRectOutline(context.pixel, context.layout.infoPanel, 2.0f, borderColor);

        GUILayout.BeginArea(context.layout.infoContent);
        Color previousContentColor = GUI.contentColor;
        GUI.contentColor = FireChampionGuiTheme.InfoTextColor(context.uiTheme, context.highContrast);
        result.infoScroll = GUILayout.BeginScrollView(result.infoScroll, false, true);
        GUILayout.Label("<b>角色说明</b>");
        if (context.roster != null)
        {
            for (int i = 0; i < context.roster.Length; i++)
            {
                DrawCharacterInfoLine(context, i);
            }
        }

        GUILayout.Label("<b>外观预留</b>");
        GUILayout.Label("<size=14>外观只改变球衣/拖尾色彩，不修改速度、甜区、扣杀或控球数值。</size>");
        GUILayout.Space(4);

        GUILayout.Space(8);
        GUILayout.Label("<b>默认键位</b>");
        GUILayout.Label("P1: A/D 移动 · W 跳 · S 短吊/扣杀 · F 挥拍 · G 技能");
        GUILayout.Label("P2: ←/→ 移动 · ↑ 跳 · ↓ 短吊/扣杀 · K 挥拍 · L 技能");
        GUILayout.Space(8);
        GUILayout.Label("<b>规则</b>");
        GUILayout.Label("7 分制，领先 2 分获胜，11 分封顶。界外/触网/落地判分。");
        GUILayout.Label("能量 3 段：1 段小技能，满 3 段可强化扣杀或角色强化技。");
        GUILayout.Space(8);
        GUILayout.Label("<b>当前档案</b>");
        GUILayout.Label(ProfileSummaryLine(profile));
        GUILayout.Label("锦标赛: 冠军 " + profile.tournamentWins + " · 最远 " + TournamentProgression.ProgressLabel(profile.tournamentBestRoundReached) + " · 奖牌 " + profile.tournamentMedals);
        if (profile.HasActiveTournamentRun(TournamentProgression.RoundCount))
        {
            GUILayout.Label("当前锦标赛: " + TournamentProgression.RoundLabel(profile.CurrentTournamentRound(TournamentProgression.RoundCount)) + " 可继续");
        }

        GUILayout.Label("练习: " + profile.practiceSessions + " 段 · 落点 " + profile.PracticeTargetAccuracyPercent().ToString("0") + "% · 甜区 " + profile.PracticeSweetSpotRatePercent().ToString("0") + "%");
        GUILayout.Label("练习最佳: 落点连中 " + profile.practiceBestTargetStreak + " · 稳定连击 " + profile.practiceBestCleanStreak);
        GUILayout.EndScrollView();
        GUI.contentColor = previousContentColor;
        GUILayout.EndArea();
    }

    private static void DrawSelectedCharacterSummary(string label, CharacterConfig cfg)
    {
        if (cfg == null)
        {
            GUILayout.Label("<size=13><b>" + label + " 未选择角色</b></size>");
            return;
        }

        GUILayout.Label("<size=13><b>" + label + " " + SafeText(cfg.displayName, "未命名") + "</b> · " + SafeText(cfg.descriptionText, "") + "</size>");
        GUILayout.Label("<size=12>定位: " + SafeText(cfg.role, "未知") + " · 能力差异: " + SafeText(cfg.differenceText, "未配置") + "</size>");
        if (Screen.height >= 680.0f && !string.IsNullOrEmpty(cfg.abilityBreakdownText))
        {
            GUILayout.Label("<size=12>能力拆解: " + cfg.abilityBreakdownText + "</size>");
        }

        GUILayout.Label("<size=12>" + SafeText(cfg.statText, "") + "</size>");
    }

    private static void DrawCharacterInfoLine(FireChampionMainMenuContext context, int index)
    {
        CharacterConfig cfg = SelectedCharacter(context.roster, index);
        if (cfg == null)
        {
            return;
        }

        GUILayout.BeginHorizontal();
        Rect iconRect = GUILayoutUtility.GetRect(46, 46, GUILayout.Width(46), GUILayout.Height(46));
        Texture2D icon = context.uiAssets == null ? null : context.uiAssets.RoleIcon(index);
        if (icon != null)
        {
            GUI.DrawTexture(iconRect, icon, ScaleMode.ScaleToFit, true);
        }

        GUILayout.BeginVertical();
        GUILayout.Label("<b>" + SafeText(cfg.code, "ROLE") + " · " + SafeText(cfg.displayName, "未命名") + "</b>  " + SafeText(cfg.role, ""));
        GUILayout.Label("<size=14>" + SafeText(cfg.descriptionText, "") + "</size>");
        GUILayout.Label("<size=14>打法: " + SafeText(cfg.playStyleText, "") + "</size>");
        GUILayout.Label("<size=14>差异: " + SafeText(cfg.differenceText, "") + "</size>");
        GUILayout.Label("<size=14>能力: " + SafeText(cfg.abilityBreakdownText, "") + "</size>");
        GUILayout.Label("<size=14>优势: " + SafeText(cfg.strengthsText, "") + "</size>");
        GUILayout.Label("<size=14>短板: " + SafeText(cfg.weaknessText, "") + "</size>");
        GUILayout.Label("<size=14>适合: " + SafeText(cfg.recommendedText, "") + "</size>");
        GUILayout.Label("<size=14>被动: " + SafeText(cfg.passiveText, "") + "</size>");
        GUILayout.Label("<size=14>小技能: " + SafeText(cfg.skillText, "") + "</size>");
        GUILayout.Label("<size=14>满能量: " + SafeText(cfg.ultimateText, "") + "</size>");
        GUILayout.Label("<size=13>" + SafeText(cfg.statText, "") + "</size>");
        DrawCharacterAbilityBars(context.pixel, cfg, false);
        GUILayout.EndVertical();
        GUILayout.EndHorizontal();
        GUILayout.Space(4);
    }

    private static void DrawCharacterAbilityBars(Texture2D pixel, CharacterConfig cfg, bool compact)
    {
        float labelWidth = compact ? 38.0f : 46.0f;
        float height = compact ? 10.0f : 12.0f;
        DrawAbilityBar(pixel, "速度", Ability01(cfg.moveSpeed, 4.7f, 6.4f), cfg.accent, labelWidth, height);
        DrawAbilityBar(pixel, "扣杀", Ability01(cfg.smashBonus, -0.25f, 1.5f), cfg.accent, labelWidth, height);
        DrawAbilityBar(pixel, "控球", Ability01(cfg.controlBonus, -0.15f, 0.85f), cfg.accent, labelWidth, height);
        DrawAbilityBar(pixel, "容错", Ability01(cfg.hitRadius - cfg.smashEndLag * 0.35f, 0.73f, 0.88f), cfg.accent, labelWidth, height);
    }

    private static void DrawAbilityBar(Texture2D pixel, string label, float value, Color accent, float labelWidth, float height)
    {
        GUILayout.BeginHorizontal(GUILayout.Height(height + 3.0f));
        GUILayout.Label("<size=11>" + label + "</size>", GUILayout.Width(labelWidth));
        Rect barRect = GUILayoutUtility.GetRect(100.0f, height, GUILayout.ExpandWidth(true), GUILayout.Height(height));
        FireChampionGuiDrawing.DrawRect(pixel, barRect, new Color(0f, 0f, 0f, 0.34f));
        Rect fillRect = new Rect(barRect.x + 1.0f, barRect.y + 1.0f, Mathf.Max(0.0f, (barRect.width - 2.0f) * value), Mathf.Max(0.0f, barRect.height - 2.0f));
        FireChampionGuiDrawing.DrawRect(pixel, fillRect, new Color(accent.r, accent.g, accent.b, 0.78f));
        GUILayout.Label("<size=11>" + Mathf.RoundToInt(value * 100.0f).ToString(CultureInfo.InvariantCulture) + "</size>", GUILayout.Width(28));
        GUILayout.EndHorizontal();
    }

    private static CharacterConfig SelectedCharacter(CharacterConfig[] roster, int index)
    {
        if (roster == null || roster.Length == 0)
        {
            return null;
        }

        return roster[Mathf.Clamp(index, 0, roster.Length - 1)];
    }

    private static CourtConfig SelectedCourt(CourtConfig[] courts, int index)
    {
        if (courts == null || courts.Length == 0)
        {
            return null;
        }

        return courts[Mathf.Clamp(index, 0, courts.Length - 1)];
    }

    private static string SafeText(string value, string fallback)
    {
        return string.IsNullOrEmpty(value) ? fallback : value;
    }
}
