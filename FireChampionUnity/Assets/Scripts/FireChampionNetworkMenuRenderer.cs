using System.Globalization;
using UnityEngine;

public enum FireChampionNetworkMenuAction
{
    None,
    Host,
    Join,
    MainMenu
}

public struct FireChampionNetworkMenuContext
{
    public Texture2D pixel;
    public Vector2 scroll;
    public string portText;
    public string joinIp;
    public RulesetConfig rules;
    public BalanceNetwork tuning;
    public string status;
    public string diagnosticsSummary;
    public bool connected;
}

public struct FireChampionNetworkMenuResult
{
    public Vector2 scroll;
    public string portText;
    public string joinIp;
    public FireChampionNetworkMenuAction action;
}

public struct FireChampionNetworkDiagnosticsContext
{
    public Texture2D pixel;
    public FireChampionPlayingOverlayLayout layout;
    public string status;
    public string diagnosticsSummary;
}

public static class FireChampionNetworkMenuRenderer
{
    private static readonly Color MenuPanel = new Color(0.03f, 0.035f, 0.04f, 0.96f);
    private static readonly Color DiagnosticsPanel = new Color(0.02f, 0.02f, 0.025f, 0.84f);

    public static FireChampionNetworkMenuResult Draw(FireChampionNetworkMenuContext context)
    {
        RulesetConfig rules = context.rules ?? RulesetConfig.Standard();
        BalanceNetwork tuning = context.tuning ?? new BalanceNetwork();
        FireChampionNetworkMenuResult result = new FireChampionNetworkMenuResult
        {
            scroll = context.scroll,
            portText = SafeText(context.portText, tuning.defaultPort.ToString(CultureInfo.InvariantCulture)),
            joinIp = SafeText(context.joinIp, "127.0.0.1"),
            action = FireChampionNetworkMenuAction.None
        };

        Rect panel = PanelRect(Screen.width, Screen.height);
        Rect content = ContentRect(panel);
        FireChampionGuiDrawing.DrawPanel(context.pixel, panel.x, panel.y, panel.width, panel.height, MenuPanel);
        GUILayout.BeginArea(content);
        result.scroll = GUILayout.BeginScrollView(result.scroll, false, true, GUIStyle.none, GUI.skin.verticalScrollbar);
        GUILayout.Label("<size=28><b>好友直连 / 局域网 IP</b></size>");
        GUILayout.Label("首版目标：同一局域网或可直连公网 IP。未来可替换为中继/房间码。");
        GUILayout.Space(8);
        result.portText = LabeledText("端口", result.portText);
        result.joinIp = LabeledText("加入 IP", result.joinIp);
        rules.pointsToWin = Mathf.RoundToInt(LabeledSlider("目标分", rules.pointsToWin, tuning.pointsMin, tuning.pointsMax));
        rules.energyMultiplier = LabeledSlider("能量倍率", rules.energyMultiplier, tuning.energyMultiplierMin, tuning.energyMultiplierMax);
        rules.ballSpeedMultiplier = LabeledSlider("球速倍率", rules.ballSpeedMultiplier, tuning.ballSpeedMultiplierMin, tuning.ballSpeedMultiplierMax);
        rules.abilitiesEnabled = GUILayout.Toggle(rules.abilitiesEnabled, "启用角色能力");
        rules.courtModifiersEnabled = GUILayout.Toggle(rules.courtModifiersEnabled, "启用场地扰动");

        GUILayout.Space(8);
        GUILayout.BeginHorizontal();
        if (GUILayout.Button("创建主机", GUILayout.Height(36)))
        {
            result.action = FireChampionNetworkMenuAction.Host;
        }

        if (GUILayout.Button("加入主机", GUILayout.Height(36)))
        {
            result.action = FireChampionNetworkMenuAction.Join;
        }
        GUILayout.EndHorizontal();

        GUILayout.Label(StatusLine(context.status));
        GUILayout.Label("<size=14>" + SafeText(context.diagnosticsSummary, "") + "</size>");
        if (GUILayout.Button("返回主菜单", GUILayout.Height(34)))
        {
            result.action = FireChampionNetworkMenuAction.MainMenu;
        }
        GUILayout.EndScrollView();
        GUILayout.EndArea();
        return result;
    }

    public static Rect PanelRect(float screenWidth, float screenHeight)
    {
        float width = Mathf.Max(360.0f, Mathf.Min(560.0f, screenWidth - 84.0f));
        float height = Mathf.Max(320.0f, screenHeight - 68.0f);
        return new Rect(42.0f, 34.0f, width, height);
    }

    public static Rect ContentRect(Rect panel)
    {
        return new Rect(panel.x + 24.0f, panel.y + 26.0f, panel.width - 48.0f, panel.height - 50.0f);
    }

    public static void DrawDiagnostics(FireChampionNetworkDiagnosticsContext context)
    {
        FireChampionGuiDrawing.DrawPanel(
            context.pixel,
            context.layout.networkDiagnosticsPanel.x,
            context.layout.networkDiagnosticsPanel.y,
            context.layout.networkDiagnosticsPanel.width,
            context.layout.networkDiagnosticsPanel.height,
            DiagnosticsPanel);

        GUILayout.BeginArea(context.layout.networkDiagnosticsContent);
        GUILayout.Label("<b>联机诊断</b>");
        GUILayout.Label("<size=14>" + StatusLine(context.status) + "</size>");
        GUILayout.Label("<size=13>" + SafeText(context.diagnosticsSummary, "") + "</size>");
        GUILayout.EndArea();
    }

    public static int ClampPort(string value, int fallback, int min, int max)
    {
        int parsed;
        if (!int.TryParse(value, out parsed))
        {
            parsed = fallback;
        }

        return Mathf.Clamp(parsed, min, max);
    }

    public static string NormalizePortText(string value, int fallback, int min, int max)
    {
        return ClampPort(value, fallback, min, max).ToString(CultureInfo.InvariantCulture);
    }

    public static string ConnectionTargetLine(string ip, int port)
    {
        return SafeText(ip, "127.0.0.1") + ":" + port.ToString(CultureInfo.InvariantCulture);
    }

    public static string StatusLine(string status)
    {
        return "网络状态: " + SafeText(status, "未连接");
    }

    public static string RulesSummaryLine(RulesetConfig rules)
    {
        RulesetConfig safe = rules ?? RulesetConfig.Standard();
        return "规则: " + safe.pointsToWin + " 分 · 能量 " + safe.energyMultiplier.ToString("0.00", CultureInfo.InvariantCulture)
            + "x · 球速 " + safe.ballSpeedMultiplier.ToString("0.00", CultureInfo.InvariantCulture) + "x";
    }

    private static string LabeledText(string label, string value)
    {
        GUILayout.BeginHorizontal();
        GUILayout.Label(label, GUILayout.Width(90));
        string next = GUILayout.TextField(SafeText(value, ""));
        GUILayout.EndHorizontal();
        return next;
    }

    private static float LabeledSlider(string label, float value, float min, float max)
    {
        GUILayout.BeginHorizontal();
        GUILayout.Label(label + ": " + value.ToString("0.00", CultureInfo.InvariantCulture), GUILayout.Width(145));
        float next = GUILayout.HorizontalSlider(value, min, max);
        GUILayout.EndHorizontal();
        return next;
    }

    private static string SafeText(string value, string fallback)
    {
        return string.IsNullOrEmpty(value) ? fallback : value;
    }
}
