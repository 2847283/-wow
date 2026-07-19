using System;

public enum FireChampionQaScreen
{
    None,
    Settings,
    Network,
    LocalPvp,
    Practice,
    Tutorial,
    Tournament,
    Pause,
    Summary,
    PlayedSummary,
    NetworkWaiting,
    NetworkConnected,
    VfxPreview,
    QuickMatch,
    AutoMatch
}

public enum FireChampionQaSummaryVariant
{
    Win,
    Loss,
    TournamentFinalWin,
    NetworkClient
}

public enum FireChampionQaTournamentState
{
    Match,
    ResumeMenu,
    RestartConfirm
}

public enum FireChampionQaSettingsState
{
    Top,
    Bottom
}

public enum FireChampionQaAnimationState
{
    Default,
    Idle,
    Footwork,
    Airborne,
    Swing
}

public static class FireChampionQaLaunch
{
    public const string ArgumentName = "-firechampion-qa-screen";
    public const string CourtArgumentName = "-firechampion-qa-court";
    public const string SummaryArgumentName = "-firechampion-qa-summary";
    public const string LeftRoleArgumentName = "-firechampion-qa-left-role";
    public const string RightRoleArgumentName = "-firechampion-qa-right-role";
    public const string TutorialStepArgumentName = "-firechampion-qa-tutorial-step";
    public const string TournamentStateArgumentName = "-firechampion-qa-tournament-state";
    public const string SettingsStateArgumentName = "-firechampion-qa-settings-state";
    public const string AnimationStateArgumentName = "-firechampion-qa-animation-state";

    public static FireChampionQaScreen FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaScreen Parse(string[] args)
    {
        if (args == null)
        {
            return FireChampionQaScreen.None;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == "firechampionqascreen" || current == "firechampion-qa-screen")
            {
                return i + 1 < args.Length ? ParseValue(args[i + 1]) : FireChampionQaScreen.None;
            }

            const string prefix = "firechampion-qa-screen=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseValue(current.Substring(prefix.Length));
            }
        }

        return FireChampionQaScreen.None;
    }

    public static int CourtIndexFromCommandLine()
    {
        return ParseCourtIndex(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaSummaryVariant SummaryVariantFromCommandLine()
    {
        return ParseSummaryVariant(Environment.GetCommandLineArgs());
    }

    public static int LeftRoleIndexFromCommandLine()
    {
        return ParseRoleIndex(Environment.GetCommandLineArgs(), LeftRoleArgumentName);
    }

    public static int RightRoleIndexFromCommandLine()
    {
        return ParseRoleIndex(Environment.GetCommandLineArgs(), RightRoleArgumentName);
    }

    public static int TutorialStepIndexFromCommandLine()
    {
        return ParseTutorialStepIndex(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaTournamentState TournamentStateFromCommandLine()
    {
        return ParseTournamentState(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaSettingsState SettingsStateFromCommandLine()
    {
        return ParseSettingsState(Environment.GetCommandLineArgs());
    }

    public static FireChampionQaAnimationState AnimationStateFromCommandLine()
    {
        return ParseAnimationState(Environment.GetCommandLineArgs());
    }

    public static int ParseCourtIndex(string[] args)
    {
        if (args == null)
        {
            return -1;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == "firechampionqacourt" || current == "firechampion-qa-court")
            {
                return i + 1 < args.Length ? ParseCourtValue(args[i + 1]) : -1;
            }

            const string prefix = "firechampion-qa-court=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseCourtValue(current.Substring(prefix.Length));
            }
        }

        return -1;
    }

    public static FireChampionQaSummaryVariant ParseSummaryVariant(string[] args)
    {
        if (args == null)
        {
            return FireChampionQaSummaryVariant.Win;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == "firechampionqasummary" || current == "firechampion-qa-summary")
            {
                return i + 1 < args.Length ? ParseSummaryValue(args[i + 1]) : FireChampionQaSummaryVariant.Win;
            }

            const string prefix = "firechampion-qa-summary=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseSummaryValue(current.Substring(prefix.Length));
            }
        }

        return FireChampionQaSummaryVariant.Win;
    }

    public static int ParseRoleIndex(string[] args, string argumentName)
    {
        if (args == null || string.IsNullOrEmpty(argumentName))
        {
            return -1;
        }

        string normalizedName = Normalize(argumentName);
        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == normalizedName)
            {
                return i + 1 < args.Length ? ParseRoleValue(args[i + 1]) : -1;
            }

            string prefix = normalizedName + "=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseRoleValue(current.Substring(prefix.Length));
            }
        }

        return -1;
    }

    public static int ParseTutorialStepIndex(string[] args)
    {
        if (args == null)
        {
            return -1;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == "firechampionqatutorialstep" || current == "firechampion-qa-tutorial-step")
            {
                return i + 1 < args.Length ? ParseTutorialStepValue(args[i + 1]) : -1;
            }

            const string prefix = "firechampion-qa-tutorial-step=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseTutorialStepValue(current.Substring(prefix.Length));
            }
        }

        return -1;
    }

    public static FireChampionQaTournamentState ParseTournamentState(string[] args)
    {
        if (args == null)
        {
            return FireChampionQaTournamentState.Match;
        }

        string normalizedName = Normalize(TournamentStateArgumentName);
        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == normalizedName)
            {
                return i + 1 < args.Length ? ParseTournamentStateValue(args[i + 1]) : FireChampionQaTournamentState.Match;
            }

            string prefix = normalizedName + "=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseTournamentStateValue(current.Substring(prefix.Length));
            }
        }

        return FireChampionQaTournamentState.Match;
    }

    public static FireChampionQaSettingsState ParseSettingsState(string[] args)
    {
        if (args == null)
        {
            return FireChampionQaSettingsState.Top;
        }

        string normalizedName = Normalize(SettingsStateArgumentName);
        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == normalizedName)
            {
                return i + 1 < args.Length ? ParseSettingsStateValue(args[i + 1]) : FireChampionQaSettingsState.Top;
            }

            string prefix = normalizedName + "=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseSettingsStateValue(current.Substring(prefix.Length));
            }
        }

        return FireChampionQaSettingsState.Top;
    }

    public static FireChampionQaAnimationState ParseAnimationState(string[] args)
    {
        if (args == null)
        {
            return FireChampionQaAnimationState.Default;
        }

        string normalizedName = Normalize(AnimationStateArgumentName);
        for (int i = 0; i < args.Length; i++)
        {
            string current = Normalize(args[i]);
            if (current == normalizedName)
            {
                return i + 1 < args.Length ? ParseAnimationStateValue(args[i + 1]) : FireChampionQaAnimationState.Default;
            }

            string prefix = normalizedName + "=";
            if (current.StartsWith(prefix, StringComparison.Ordinal))
            {
                return ParseAnimationStateValue(current.Substring(prefix.Length));
            }
        }

        return FireChampionQaAnimationState.Default;
    }

    public static FireChampionQaScreen ParseValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "settings") return FireChampionQaScreen.Settings;
        if (normalized == "network") return FireChampionQaScreen.Network;
        if (normalized == "local" || normalized == "localpvp" || normalized == "local-pvp" || normalized == "pvp") return FireChampionQaScreen.LocalPvp;
        if (normalized == "practice") return FireChampionQaScreen.Practice;
        if (normalized == "tutorial") return FireChampionQaScreen.Tutorial;
        if (normalized == "tournament") return FireChampionQaScreen.Tournament;
        if (normalized == "pause") return FireChampionQaScreen.Pause;
        if (normalized == "summary") return FireChampionQaScreen.Summary;
        if (normalized == "playedsummary" || normalized == "played-summary" || normalized == "match-summary" || normalized == "completed-match") return FireChampionQaScreen.PlayedSummary;
        if (normalized == "networkwaiting" || normalized == "network-waiting") return FireChampionQaScreen.NetworkWaiting;
        if (normalized == "networkconnected" || normalized == "network-connected" || normalized == "connected-network" || normalized == "connected") return FireChampionQaScreen.NetworkConnected;
        if (normalized == "vfx" || normalized == "vfxpreview" || normalized == "vfx-preview") return FireChampionQaScreen.VfxPreview;
        if (normalized == "quick" || normalized == "quickai" || normalized == "quick-ai" || normalized == "quick-match") return FireChampionQaScreen.QuickMatch;
        if (normalized == "autoplay" || normalized == "auto-play" || normalized == "automatch" || normalized == "auto-match" || normalized == "long-run") return FireChampionQaScreen.AutoMatch;
        return FireChampionQaScreen.None;
    }

    private static int ParseCourtValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "dojo") return 0;
        if (normalized == "rooftop" || normalized == "roof") return 1;
        if (normalized == "future" || normalized == "futurecourt" || normalized == "future-court") return 2;

        int index;
        if (int.TryParse(normalized, out index))
        {
            return index;
        }

        return -1;
    }

    private static FireChampionQaSummaryVariant ParseSummaryValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "loss" || normalized == "lose" || normalized == "defeat") return FireChampionQaSummaryVariant.Loss;
        if (normalized == "tournament" || normalized == "tournamentfinal" || normalized == "tournament-final" || normalized == "final") return FireChampionQaSummaryVariant.TournamentFinalWin;
        if (normalized == "network" || normalized == "networkclient" || normalized == "network-client" || normalized == "client") return FireChampionQaSummaryVariant.NetworkClient;
        return FireChampionQaSummaryVariant.Win;
    }

    private static int ParseRoleValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "core") return 0;
        if (normalized == "dash") return 1;
        if (normalized == "heavy") return 2;
        if (normalized == "trick") return 3;

        int index;
        if (int.TryParse(normalized, out index))
        {
            return index;
        }

        return -1;
    }

    private static int ParseTutorialStepValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "move" || normalized == "movement" || normalized == "jump") return 0;
        if (normalized == "serve") return 1;
        if (normalized == "hit" || normalized == "swing") return 2;
        if (normalized == "smash") return 3;
        if (normalized == "skill" || normalized == "ability") return 4;
        if (normalized == "complete" || normalized == "completed" || normalized == "done") return TutorialCoachData.StepCount;

        int stepNumber;
        if (int.TryParse(normalized, out stepNumber))
        {
            if (stepNumber <= 0)
            {
                return 0;
            }

            return Math.Min(TutorialCoachData.StepCount, stepNumber - 1);
        }

        return -1;
    }

    private static FireChampionQaTournamentState ParseTournamentStateValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "resume" || normalized == "resumemenu" || normalized == "resume-menu" || normalized == "continue" || normalized == "continue-menu")
        {
            return FireChampionQaTournamentState.ResumeMenu;
        }

        if (normalized == "restart" || normalized == "restartconfirm" || normalized == "restart-confirm" || normalized == "confirm")
        {
            return FireChampionQaTournamentState.RestartConfirm;
        }

        return FireChampionQaTournamentState.Match;
    }

    private static FireChampionQaSettingsState ParseSettingsStateValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "bottom" || normalized == "archive" || normalized == "profile" || normalized == "records" || normalized == "save")
        {
            return FireChampionQaSettingsState.Bottom;
        }

        return FireChampionQaSettingsState.Top;
    }

    private static FireChampionQaAnimationState ParseAnimationStateValue(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "idle") return FireChampionQaAnimationState.Idle;
        if (normalized == "footwork" || normalized == "move" || normalized == "movement") return FireChampionQaAnimationState.Footwork;
        if (normalized == "airborne" || normalized == "air" || normalized == "jump") return FireChampionQaAnimationState.Airborne;
        if (normalized == "swing" || normalized == "hit" || normalized == "contact") return FireChampionQaAnimationState.Swing;
        return FireChampionQaAnimationState.Default;
    }

    private static string Normalize(string value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return "";
        }

        return value.Trim().TrimStart('-', '/').ToLowerInvariant();
    }
}
