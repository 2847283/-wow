using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

public enum FireChampionNetworkPlayerQaRole
{
    None,
    Host,
    Client
}

public sealed class FireChampionNetworkPlayerFlowQaConfig
{
    public FireChampionNetworkPlayerQaRole role;
    public string reportPath = "";
    public string address = "127.0.0.1";
    public int port = 27846;
    public float timeoutSeconds = 20.0f;
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return role != FireChampionNetworkPlayerQaRole.None && !string.IsNullOrEmpty(reportPath); }
    }
}

public sealed class FireChampionNetworkPlayerFlowQaResult
{
    public FireChampionNetworkPlayerQaRole role;
    public bool connected;
    public bool correctMode;
    public bool inputTraffic;
    public bool snapshotTraffic;
    public bool localSnapshotsWithinEnvelope;
    public bool roundTripObserved;
    public bool scoreAdvanced;
    public bool summaryReached;
    public bool terminalStateSynchronized;
    public bool remoteDisconnectDetected;
    public bool disconnectCleanup;
    public bool profileSaveSuppressed;
    public bool profileFilesUnchanged;
    public bool pathsOnFDrive;
    public bool finiteState;
    public int leftScore;
    public int rightScore;
    public int leftGames;
    public int rightGames;
    public int sentInputs;
    public int sentSnapshots;
    public int receivedInputs;
    public int receivedSnapshots;
    public int sentPings;
    public int receivedPongs;
    public int malformedPackets;
    public double lastRoundTripMs;
    public string finalPhase = "";
    public string profilePath = "";
    public string reportPath = "";
    public string firstInvalidSnapshot = "";
    public string failure = "";

    public bool Passed
    {
        get
        {
            bool hostDisconnectGate = role != FireChampionNetworkPlayerQaRole.Host || remoteDisconnectDetected;
            return role != FireChampionNetworkPlayerQaRole.None
                && connected
                && correctMode
                && inputTraffic
                && snapshotTraffic
                && localSnapshotsWithinEnvelope
                && roundTripObserved
                && scoreAdvanced
                && summaryReached
                && terminalStateSynchronized
                && hostDisconnectGate
                && disconnectCleanup
                && profileSaveSuppressed
                && profileFilesUnchanged
                && pathsOnFDrive
                && finiteState
                && malformedPackets == 0
                && string.IsNullOrEmpty(failure);
        }
    }

    public void FinalizeAssessment()
    {
        StringBuilder builder = new StringBuilder(failure ?? "");
        AppendFailure(builder, role != FireChampionNetworkPlayerQaRole.None, "role");
        AppendFailure(builder, connected, "connected");
        AppendFailure(builder, correctMode, "mode");
        AppendFailure(builder, inputTraffic, "input-traffic");
        AppendFailure(builder, snapshotTraffic, "snapshot-traffic");
        AppendFailure(builder, localSnapshotsWithinEnvelope, "local-snapshot-envelope");
        AppendFailure(builder, roundTripObserved, "round-trip");
        AppendFailure(builder, scoreAdvanced, "score");
        AppendFailure(builder, summaryReached, "summary");
        AppendFailure(builder, terminalStateSynchronized, "terminal-state");
        if (role == FireChampionNetworkPlayerQaRole.Host)
        {
            AppendFailure(builder, remoteDisconnectDetected, "remote-disconnect");
        }
        AppendFailure(builder, disconnectCleanup, "disconnect-cleanup");
        AppendFailure(builder, profileSaveSuppressed, "save-suppression");
        AppendFailure(builder, profileFilesUnchanged, "profile-files");
        AppendFailure(builder, pathsOnFDrive, "f-drive-paths");
        AppendFailure(builder, finiteState, "finite-state");
        AppendFailure(builder, malformedPackets == 0, "malformed-packets");
        failure = builder.ToString();
    }

    private static void AppendFailure(StringBuilder builder, bool condition, string label)
    {
        if (condition) return;
        if (builder.Length > 0) builder.Append(',');
        builder.Append(label);
    }
}

public static class FireChampionNetworkPlayerFlowQa
{
    public const string RoleArgumentName = "-firechampion-qa-network-player-role";
    public const string ReportArgumentName = "-firechampion-qa-network-player-report";
    public const string AddressArgumentName = "-firechampion-qa-network-player-address";
    public const string PortArgumentName = "-firechampion-qa-network-player-port";
    public const string TimeoutArgumentName = "-firechampion-qa-network-player-timeout";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-network-player";

    public static FireChampionNetworkPlayerFlowQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionNetworkPlayerFlowQaConfig Parse(string[] args)
    {
        FireChampionNetworkPlayerFlowQaConfig config = new FireChampionNetworkPlayerFlowQaConfig();
        if (args == null) return config;

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == Normalize(RoleArgumentName))
            {
                config.role = i + 1 < args.Length ? ParseRole(args[i + 1]) : FireChampionNetworkPlayerQaRole.None;
                continue;
            }
            if (TryInlineValue(current, Normalize(RoleArgumentName), raw, out string roleValue))
            {
                config.role = ParseRole(roleValue);
                continue;
            }
            if (current == Normalize(ReportArgumentName))
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }
            if (TryInlineValue(current, Normalize(ReportArgumentName), raw, out string reportValue))
            {
                config.reportPath = NormalizePath(reportValue);
                continue;
            }
            if (current == Normalize(AddressArgumentName))
            {
                config.address = i + 1 < args.Length ? NormalizeAddress(args[i + 1]) : config.address;
                continue;
            }
            if (TryInlineValue(current, Normalize(AddressArgumentName), raw, out string addressValue))
            {
                config.address = NormalizeAddress(addressValue);
                continue;
            }
            if (current == Normalize(PortArgumentName))
            {
                config.port = i + 1 < args.Length ? ParsePort(args[i + 1], config.port) : config.port;
                continue;
            }
            if (TryInlineValue(current, Normalize(PortArgumentName), raw, out string portValue))
            {
                config.port = ParsePort(portValue, config.port);
                continue;
            }
            if (current == Normalize(TimeoutArgumentName))
            {
                config.timeoutSeconds = i + 1 < args.Length ? ParseTimeout(args[i + 1], config.timeoutSeconds) : config.timeoutSeconds;
                continue;
            }
            if (TryInlineValue(current, Normalize(TimeoutArgumentName), raw, out string timeoutValue))
            {
                config.timeoutSeconds = ParseTimeout(timeoutValue, config.timeoutSeconds);
                continue;
            }
            if (current == Normalize(QuitAfterReportArgumentName))
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static IEnumerator WriteReportAndMaybeQuit(
        FireChampionNetworkPlayerFlowQaConfig config,
        FireChampionNetworkPlayerFlowQaResult result)
    {
        if (config == null || !config.IsRequested) yield break;
        FireChampionNetworkPlayerFlowQaResult safe = result ?? new FireChampionNetworkPlayerFlowQaResult { role = config.role };
        safe.FinalizeAssessment();
        if (FireChampionQaReportWriter.TryWriteAllText("network player flow", config.reportPath, ReportText(safe)))
        {
            Debug.Log("Fire Champion network Player flow QA report written: " + config.reportPath + " (passed=" + safe.Passed + ")");
        }
        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static string ReportText(FireChampionNetworkPlayerFlowQaResult result)
    {
        FireChampionNetworkPlayerFlowQaResult safe = result ?? new FireChampionNetworkPlayerFlowQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Network Player Flow QA");
        Append(builder, "passed", safe.Passed);
        builder.AppendLine("role=" + safe.role);
        Append(builder, "connected", safe.connected);
        Append(builder, "correctMode", safe.correctMode);
        Append(builder, "inputTraffic", safe.inputTraffic);
        Append(builder, "snapshotTraffic", safe.snapshotTraffic);
        Append(builder, "localSnapshotsWithinEnvelope", safe.localSnapshotsWithinEnvelope);
        Append(builder, "roundTripObserved", safe.roundTripObserved);
        Append(builder, "scoreAdvanced", safe.scoreAdvanced);
        Append(builder, "summaryReached", safe.summaryReached);
        Append(builder, "terminalStateSynchronized", safe.terminalStateSynchronized);
        Append(builder, "remoteDisconnectDetected", safe.remoteDisconnectDetected);
        Append(builder, "disconnectCleanup", safe.disconnectCleanup);
        Append(builder, "profileSaveSuppressed", safe.profileSaveSuppressed);
        Append(builder, "profileFilesUnchanged", safe.profileFilesUnchanged);
        Append(builder, "pathsOnFDrive", safe.pathsOnFDrive);
        Append(builder, "finiteState", safe.finiteState);
        Append(builder, "leftScore", safe.leftScore);
        Append(builder, "rightScore", safe.rightScore);
        Append(builder, "leftGames", safe.leftGames);
        Append(builder, "rightGames", safe.rightGames);
        Append(builder, "sentInputs", safe.sentInputs);
        Append(builder, "sentSnapshots", safe.sentSnapshots);
        Append(builder, "receivedInputs", safe.receivedInputs);
        Append(builder, "receivedSnapshots", safe.receivedSnapshots);
        Append(builder, "sentPings", safe.sentPings);
        Append(builder, "receivedPongs", safe.receivedPongs);
        Append(builder, "malformedPackets", safe.malformedPackets);
        Append(builder, "lastRoundTripMs", safe.lastRoundTripMs);
        builder.AppendLine("finalPhase=" + safe.finalPhase);
        builder.AppendLine("profilePath=" + safe.profilePath);
        builder.AppendLine("reportPath=" + safe.reportPath);
        builder.AppendLine("firstInvalidSnapshot=" + safe.firstInvalidSnapshot);
        builder.AppendLine("failure=" + safe.failure);
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    public static bool IsPathOnFDrive(string path)
    {
        if (string.IsNullOrEmpty(path)) return false;
        string root = Path.GetPathRoot(Path.GetFullPath(path));
        return string.Equals(root, "F:\\", StringComparison.OrdinalIgnoreCase);
    }

    private static FireChampionNetworkPlayerQaRole ParseRole(string value)
    {
        string normalized = Normalize(value);
        if (normalized == "host") return FireChampionNetworkPlayerQaRole.Host;
        if (normalized == "client") return FireChampionNetworkPlayerQaRole.Client;
        return FireChampionNetworkPlayerQaRole.None;
    }

    private static int ParsePort(string value, int fallback)
    {
        return int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out int parsed)
            ? Mathf.Clamp(parsed, 1024, 65535)
            : fallback;
    }

    private static float ParseTimeout(string value, float fallback)
    {
        return float.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out float parsed)
            ? Mathf.Clamp(parsed, 5.0f, 60.0f)
            : fallback;
    }

    private static string NormalizeAddress(string value)
    {
        string normalized = (value ?? "").Trim().Trim('"');
        return string.IsNullOrEmpty(normalized) ? "127.0.0.1" : normalized;
    }

    private static string NormalizePath(string value)
    {
        string normalized = (value ?? "").Trim().Trim('"');
        return string.IsNullOrEmpty(normalized) ? "" : Path.GetFullPath(normalized);
    }

    private static string Normalize(string value)
    {
        return (value ?? "").Trim().TrimStart('-', '/').ToLowerInvariant();
    }

    private static bool TryInlineValue(string normalized, string argumentName, string raw, out string value)
    {
        string prefix = argumentName + "=";
        if (normalized.StartsWith(prefix, StringComparison.Ordinal))
        {
            value = raw.Substring(raw.IndexOf('=') + 1);
            return true;
        }
        value = "";
        return false;
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.Append(key).Append('=').AppendLine(value ? "true" : "false");
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString(CultureInfo.InvariantCulture));
    }

    private static void Append(StringBuilder builder, string key, double value)
    {
        builder.Append(key).Append('=').AppendLine(value.ToString("0.###", CultureInfo.InvariantCulture));
    }
}
