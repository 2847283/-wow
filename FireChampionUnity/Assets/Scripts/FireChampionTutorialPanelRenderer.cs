using UnityEngine;

public enum FireChampionTutorialPanelAction
{
    None,
    ResetTutorial,
    SkipStep,
    CompleteAndMainMenu
}

public struct FireChampionTutorialPanelContext
{
    public Texture2D pixel;
    public FireChampionPlayingOverlayLayout layout;
    public TutorialProgressTracker progress;
    public TutorialInputState inputState;
    public bool waitingForServe;
    public int skillUses;
    public float currentEnergy;
    public float maxEnergy;
}

public static class FireChampionTutorialPanelRenderer
{
    private static readonly Color Panel = new Color(0.02f, 0.02f, 0.025f, 0.9f);
    private static readonly Color ActiveChip = new Color(0.35f, 1.0f, 0.62f, 1.0f);
    private static readonly Color InactiveChip = new Color(1f, 1f, 1f, 0.82f);

    public static FireChampionTutorialPanelAction Draw(FireChampionTutorialPanelContext context)
    {
        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.tutorialPanel.x,
            context.layout.tutorialPanel.y,
            context.layout.tutorialPanel.width,
            context.layout.tutorialPanel.height,
            Panel);

        TutorialProgressTracker progress = context.progress ?? new TutorialProgressTracker();
        GUILayout.BeginArea(context.layout.tutorialContent);
        GUILayout.Label("<b>" + HeaderText(progress) + "</b>");
        GUILayout.Label(InstructionText(progress));
        GUILayout.Label("<size=14>" + ProgressText(context) + "</size>");
        GUILayout.Label("<size=14>提示: " + HintText(progress) + "</size>");
        string recoveryLine = RecoveryLine(progress);
        if (!string.IsNullOrEmpty(recoveryLine))
        {
            GUILayout.Label(recoveryLine);
        }

        DrawInputHints(context.inputState);
        GUILayout.Space(6);
        GUILayout.Label("目标: 移动、发球、击球、扣杀、技能，掌握后可直接进入快速比赛。");
        GUILayout.EndArea();
        return DrawActionButtons(context.layout.tutorialActions);
    }

    public static string HeaderText(TutorialProgressTracker progress)
    {
        TutorialProgressTracker safe = progress ?? new TutorialProgressTracker();
        TutorialCoachStep step = safe.CurrentStep;
        int shownStep = Mathf.Min(safe.Step + 1, TutorialCoachData.StepCount);
        return "交互教程 " + shownStep + "/" + TutorialCoachData.StepCount + " · " + step.title;
    }

    public static string InstructionText(TutorialProgressTracker progress)
    {
        TutorialProgressTracker safe = progress ?? new TutorialProgressTracker();
        return safe.InstructionText();
    }

    public static string ProgressText(FireChampionTutorialPanelContext context)
    {
        TutorialProgressTracker progress = context.progress ?? new TutorialProgressTracker();
        return progress.ProgressText(context.waitingForServe, context.skillUses, context.currentEnergy, context.maxEnergy);
    }

    public static string HintText(TutorialProgressTracker progress)
    {
        TutorialProgressTracker safe = progress ?? new TutorialProgressTracker();
        return safe.HintText();
    }

    public static string RecoveryLine(TutorialProgressTracker progress)
    {
        if (progress == null || string.IsNullOrEmpty(progress.RecoveryHint))
        {
            return "";
        }

        return "<color=yellow><size=14>教练: " + progress.RecoveryHint + "</size></color>";
    }

    public static string KeyChipText(string key, string label)
    {
        return "<b>" + key + "</b>\n<size=12>" + label + "</size>";
    }

    private static FireChampionTutorialPanelAction DrawActionButtons(Rect area)
    {
        FireChampionTutorialPanelAction action = FireChampionTutorialPanelAction.None;
        GUILayout.BeginArea(area);
        GUILayout.BeginHorizontal();
        if (GUILayout.Button("重置教程"))
        {
            action = FireChampionTutorialPanelAction.ResetTutorial;
        }
        else if (GUILayout.Button("跳过本步"))
        {
            action = FireChampionTutorialPanelAction.SkipStep;
        }
        else if (GUILayout.Button("完成并返回主菜单"))
        {
            action = FireChampionTutorialPanelAction.CompleteAndMainMenu;
        }

        GUILayout.EndHorizontal();
        GUILayout.EndArea();
        return action;
    }

    private static void DrawInputHints(TutorialInputState inputState)
    {
        GUILayout.BeginHorizontal();
        DrawKeyChip("A/D", inputState.moving, "移动");
        DrawKeyChip("W", inputState.jumping, "跳跃/挑高");
        DrawKeyChip("S", inputState.pressingDown, "短吊/扣杀");
        DrawKeyChip("F", inputState.swinging, "挥拍");
        DrawKeyChip("G", inputState.usingSkill, "技能");
        GUILayout.EndHorizontal();
    }

    private static void DrawKeyChip(string key, bool active, string label)
    {
        Color oldColor = GUI.color;
        GUI.color = active ? ActiveChip : InactiveChip;
        GUILayout.Box(KeyChipText(key, label), GUILayout.Width(92), GUILayout.Height(42));
        GUI.color = oldColor;
    }
}
