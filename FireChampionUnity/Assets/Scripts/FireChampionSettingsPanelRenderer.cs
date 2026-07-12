using UnityEngine;

public enum FireChampionSettingsPanelAction
{
    None,
    SaveSettings,
    ResetAiMemory,
    ResetKeyBindings,
    ClearPracticeHistory,
    MainMenu
}

public struct FireChampionSettingsPanelContext
{
    public Texture2D pixel;
    public Vector2 scroll;
    public ProfileData profile;
    public string dataDirectory;
    public string lastStatus;
    public string rebindTarget;
}

public struct FireChampionSettingsPanelResult
{
    public Vector2 scroll;
    public string rebindTarget;
    public FireChampionSettingsPanelAction action;
}

public static class FireChampionSettingsPanelRenderer
{
    private static readonly Color Panel = new Color(0.03f, 0.035f, 0.04f, 0.96f);

    public static FireChampionSettingsPanelResult Draw(FireChampionSettingsPanelContext context)
    {
        ProfileData profile = context.profile ?? new ProfileData();
        FireChampionSettingsPanelResult result = new FireChampionSettingsPanelResult
        {
            scroll = context.scroll,
            rebindTarget = context.rebindTarget ?? "",
            action = FireChampionSettingsPanelAction.None
        };

        FireChampionGuiDrawing.DrawPanel(context.pixel, 34, 28, 590, Screen.height - 56, Panel);
        GUILayout.BeginArea(new Rect(58, 54, 540, Screen.height - 100));
        result.scroll = GUILayout.BeginScrollView(result.scroll, false, true);
        GUILayout.Label("<size=28><b>设置</b></size>");
        profile.nickname = NormalizeNickname(LabeledText("本地昵称", profile.nickname));
        profile.masterVolume = LabeledSlider("主音量", profile.masterVolume, 0.0f, 1.0f);
        profile.screenShake = GUILayout.Toggle(profile.screenShake, "屏幕震动");
        profile.highContrast = GUILayout.Toggle(profile.highContrast, "高对比 HUD");
        GUILayout.Space(10);
        GUILayout.Label("<b>P1 键位</b>");
        DrawBindingRows(profile.p1, true, ref result);
        GUILayout.Space(6);
        GUILayout.Label("<b>P2 键位</b>");
        DrawBindingRows(profile.p2, false, ref result);
        GUILayout.Space(10);

        FireChampionSettingsPanelAction action = DrawSettingsActions();
        if (action != FireChampionSettingsPanelAction.None)
        {
            result.action = action;
        }

        GUILayout.BeginHorizontal();
        if (GUILayout.Button("清空练习历史"))
        {
            result.action = FireChampionSettingsPanelAction.ClearPracticeHistory;
        }
        GUILayout.EndHorizontal();

        GUILayout.Space(10);
        GUILayout.Label("<b>档案位置</b>");
        GUILayout.Label(DataDirectoryLine(context.dataDirectory));
        GUILayout.Label(StatusLine(context.lastStatus));
        GUILayout.Label(RecordLine(profile));

        if (GUILayout.Button("返回主菜单", GUILayout.Height(34)))
        {
            result.action = FireChampionSettingsPanelAction.MainMenu;
        }

        string prompt = RebindPrompt(result.rebindTarget);
        if (!string.IsNullOrEmpty(prompt))
        {
            GUILayout.Label(prompt);
        }

        GUILayout.EndScrollView();
        GUILayout.EndArea();
        return result;
    }

    public static string NormalizeNickname(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return "Player";
        }

        string trimmed = value.Trim();
        return trimmed.Length > 16 ? trimmed.Substring(0, 16) : trimmed;
    }

    public static string DataDirectoryLine(string dataDirectory)
    {
        return "目录: " + (string.IsNullOrEmpty(dataDirectory) ? "<未知>" : dataDirectory);
    }

    public static string StatusLine(string status)
    {
        return "状态: " + (string.IsNullOrEmpty(status) ? "<暂无>" : status);
    }

    public static string RecordLine(ProfileData profile)
    {
        ProfileData safe = profile ?? new ProfileData();
        return "战绩: " + safe.totalWins + " 胜 / " + safe.totalLosses + " 负 · 徽章 " + safe.badges + " · 锦标赛奖牌 " + safe.tournamentMedals;
    }

    public static string RebindPrompt(string target)
    {
        return string.IsNullOrEmpty(target) ? "" : "<color=yellow>按下一个新按键绑定: " + target + "</color>";
    }

    public static string BindingButtonLabel(KeyCode current)
    {
        return current.ToString();
    }

    private static FireChampionSettingsPanelAction DrawSettingsActions()
    {
        FireChampionSettingsPanelAction action = FireChampionSettingsPanelAction.None;
        GUILayout.BeginHorizontal();
        if (GUILayout.Button("保存设置"))
        {
            action = FireChampionSettingsPanelAction.SaveSettings;
        }
        else if (GUILayout.Button("重置 AI 习惯"))
        {
            action = FireChampionSettingsPanelAction.ResetAiMemory;
        }
        else if (GUILayout.Button("重置键位"))
        {
            action = FireChampionSettingsPanelAction.ResetKeyBindings;
        }

        GUILayout.EndHorizontal();
        return action;
    }

    private static void DrawBindingRows(KeyBinding binding, bool isP1, ref FireChampionSettingsPanelResult result)
    {
        if (binding == null)
        {
            return;
        }

        if (isP1)
        {
            DrawBindingRow("P1 左", FireChampionInputMapper.P1Left, binding.left, ref result);
            DrawBindingRow("P1 右", FireChampionInputMapper.P1Right, binding.right, ref result);
            DrawBindingRow("P1 跳/上", FireChampionInputMapper.P1Up, binding.up, ref result);
            DrawBindingRow("P1 下压", FireChampionInputMapper.P1Down, binding.down, ref result);
            DrawBindingRow("P1 挥拍", FireChampionInputMapper.P1Swing, binding.swing, ref result);
            DrawBindingRow("P1 技能", FireChampionInputMapper.P1Skill, binding.skill, ref result);
        }
        else
        {
            DrawBindingRow("P2 左", FireChampionInputMapper.P2Left, binding.left, ref result);
            DrawBindingRow("P2 右", FireChampionInputMapper.P2Right, binding.right, ref result);
            DrawBindingRow("P2 跳/上", FireChampionInputMapper.P2Up, binding.up, ref result);
            DrawBindingRow("P2 下压", FireChampionInputMapper.P2Down, binding.down, ref result);
            DrawBindingRow("P2 挥拍", FireChampionInputMapper.P2Swing, binding.swing, ref result);
            DrawBindingRow("P2 技能", FireChampionInputMapper.P2Skill, binding.skill, ref result);
        }
    }

    private static void DrawBindingRow(string label, string target, KeyCode current, ref FireChampionSettingsPanelResult result)
    {
        GUILayout.BeginHorizontal();
        GUILayout.Label(label, GUILayout.Width(90));
        if (GUILayout.Button(BindingButtonLabel(current), GUILayout.Width(140)))
        {
            result.rebindTarget = target;
        }

        GUILayout.EndHorizontal();
    }

    private static string LabeledText(string label, string value)
    {
        GUILayout.BeginHorizontal();
        GUILayout.Label(label, GUILayout.Width(90));
        string next = GUILayout.TextField(value ?? "", GUILayout.Width(230));
        GUILayout.EndHorizontal();
        return next;
    }

    private static float LabeledSlider(string label, float value, float min, float max)
    {
        float safeMin = Mathf.Min(min, max);
        float safeMax = Mathf.Max(min, max);
        float safeValue = Mathf.Clamp(value, safeMin, safeMax);
        GUILayout.BeginHorizontal();
        GUILayout.Label(label + ": " + safeValue.ToString("0.00"), GUILayout.Width(145));
        float next = GUILayout.HorizontalSlider(safeValue, safeMin, safeMax, GUILayout.Width(230));
        GUILayout.EndHorizontal();
        return next;
    }
}
