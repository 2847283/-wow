using System.Collections.Generic;
using UnityEngine;

public enum FireChampionPracticePanelAction
{
    None,
    NewTarget,
    ResetStats,
    ResetBall,
    MainMenu
}

public struct FireChampionPracticePanelContext
{
    public Texture2D pixel;
    public FireChampionPlayingOverlayLayout layout;
    public Vector2 scroll;
    public BalancePracticeTuning practice;
    public PracticeDrillState drill;
    public HitTimingFeedback timing;
    public PracticeShotTimeline timeline;
    public ProfileData profile;
    public float ballSpeed;
    public float energyMultiplier;
    public bool feederEnabled;
}

public struct FireChampionPracticePanelResult
{
    public Vector2 scroll;
    public float ballSpeed;
    public float energyMultiplier;
    public bool feederEnabled;
    public FireChampionPracticePanelAction action;
}

public static class FireChampionPracticePanelRenderer
{
    private static readonly Color Panel = new Color(0.02f, 0.02f, 0.025f, 0.88f);

    public static FireChampionPracticePanelResult Draw(FireChampionPracticePanelContext context)
    {
        BalancePracticeTuning practice = context.practice ?? new BalancePracticeTuning();
        FireChampionPracticePanelResult result = new FireChampionPracticePanelResult
        {
            scroll = context.scroll,
            ballSpeed = context.ballSpeed,
            energyMultiplier = context.energyMultiplier,
            feederEnabled = context.feederEnabled,
            action = FireChampionPracticePanelAction.None
        };

        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.practicePanel.x,
            context.layout.practicePanel.y,
            context.layout.practicePanel.width,
            context.layout.practicePanel.height,
            Panel);

        GUILayout.BeginArea(context.layout.practiceContent);
        result.scroll = GUILayout.BeginScrollView(result.scroll);
        GUILayout.Label("<b>自由沙盒</b>");
        result.ballSpeed = LabeledSlider("球速", result.ballSpeed, practice.ballSpeedMin, practice.ballSpeedMax);
        result.energyMultiplier = LabeledSlider("能量倍率", result.energyMultiplier, practice.energyMultiplierMin, practice.energyMultiplierMax);
        result.feederEnabled = GUILayout.Toggle(result.feederEnabled, "AI 喂球/陪练");
        GUILayout.Space(4);
        GUILayout.Label(PracticeTargetLine(context.drill));
        GUILayout.Label(PracticeStreakLine(context.drill));
        GUILayout.Label("击球手感: " + SafeTiming(context.timing).LastFeedback);
        GUILayout.Label(PracticeTimingLine(context.timing));
        GUILayout.Label("<size=14>" + SafeTiming(context.timing).LastHint + "</size>");
        DrawPracticeTimeline(context.timeline);
        GUILayout.Label(PracticeHistoryLine(context.profile));
        GUILayout.Label(PracticeHistoryFeelLine(context.profile));
        result.action = DrawActionButtons();
        GUILayout.EndScrollView();
        GUILayout.EndArea();
        return result;
    }

    public static string PracticeTargetLine(PracticeDrillState drill)
    {
        int attempts = drill == null ? 0 : drill.Attempts;
        int hits = drill == null ? 0 : drill.Hits;
        float accuracy = attempts <= 0 ? 0.0f : hits * 100.0f / attempts;
        return "落点目标: " + hits + "/" + attempts + "  命中率 " + accuracy.ToString("0") + "%";
    }

    public static string PracticeStreakLine(PracticeDrillState drill)
    {
        int streak = drill == null ? 0 : drill.Streak;
        int best = drill == null ? 0 : drill.BestStreak;
        return "连续命中: " + streak + "  最佳: " + best;
    }

    public static string PracticeTimingLine(HitTimingFeedback timing)
    {
        HitTimingFeedback safe = SafeTiming(timing);
        return "甜区率 " + safe.SweetSpotRate().ToString("0") + "% · 稳定率 " + safe.CleanRate().ToString("0") + "% · 最佳连击 " + safe.BestCleanStreak;
    }

    public static string PracticeHistoryLine(ProfileData profile)
    {
        ProfileData safe = profile ?? new ProfileData();
        return "<size=14>练习历史: " + safe.practiceSessions + " 段 · 落点 " + safe.practiceTargetHits + "/" + safe.practiceTargetAttempts + " (" + safe.PracticeTargetAccuracyPercent().ToString("0") + "%)</size>";
    }

    public static string PracticeHistoryFeelLine(ProfileData profile)
    {
        ProfileData safe = profile ?? new ProfileData();
        return "<size=14>历史手感: 甜区 " + safe.PracticeSweetSpotRatePercent().ToString("0") + "% · 稳定 " + safe.PracticeCleanRatePercent().ToString("0") + "% · 最佳连击 " + safe.practiceBestCleanStreak + "</size>";
    }

    public static IReadOnlyList<string> PracticeTimelineLines(PracticeShotTimeline timeline, int maxRows)
    {
        List<string> lines = new List<string>();
        if (timeline == null || timeline.Count == 0)
        {
            lines.Add("还没有记录。用 P1 击球后这里会显示质量和落点。");
            return lines;
        }

        int rows = Mathf.Min(Mathf.Max(0, maxRows), timeline.Count);
        for (int i = 0; i < rows; i++)
        {
            lines.Add(timeline.Entries[i].BuildLine());
        }

        return lines;
    }

    private static FireChampionPracticePanelAction DrawActionButtons()
    {
        if (GUILayout.Button("换一个落点目标"))
        {
            return FireChampionPracticePanelAction.NewTarget;
        }

        if (GUILayout.Button("重置练习统计"))
        {
            return FireChampionPracticePanelAction.ResetStats;
        }

        if (GUILayout.Button("重置球"))
        {
            return FireChampionPracticePanelAction.ResetBall;
        }

        if (GUILayout.Button("返回主菜单"))
        {
            return FireChampionPracticePanelAction.MainMenu;
        }

        return FireChampionPracticePanelAction.None;
    }

    private static void DrawPracticeTimeline(PracticeShotTimeline timeline)
    {
        GUILayout.Space(2);
        GUILayout.Label("<b>最近击球</b>");
        foreach (string line in PracticeTimelineLines(timeline, 4))
        {
            GUILayout.Label("<size=13>" + line + "</size>");
        }
    }

    private static float LabeledSlider(string label, float value, float min, float max)
    {
        float safeMin = Mathf.Min(min, max);
        float safeMax = Mathf.Max(min, max);
        float safeValue = Mathf.Clamp(value, safeMin, safeMax);
        GUILayout.Label(label + ": " + safeValue.ToString("0.0"));
        return GUILayout.HorizontalSlider(safeValue, safeMin, safeMax, GUILayout.Width(230));
    }

    private static HitTimingFeedback SafeTiming(HitTimingFeedback timing)
    {
        return timing ?? new HitTimingFeedback();
    }
}
