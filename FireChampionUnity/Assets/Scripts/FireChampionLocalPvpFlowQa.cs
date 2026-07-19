using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

public sealed class FireChampionLocalPvpFlowQaConfig
{
    public string reportPath = "";
    public bool quitAfterReport;

    public bool IsRequested
    {
        get { return !string.IsNullOrEmpty(reportPath); }
    }
}

public struct FireChampionFileFingerprint
{
    public bool exists;
    public bool readable;
    public long length;
    public long lastWriteUtcTicks;
    public string sha256;
}

public sealed class FireChampionLocalPvpFlowQaResult
{
    public bool modeCorrect;
    public bool twoHumanPlayers;
    public bool abilitiesEnabled;
    public bool leftMoved;
    public bool rightMoved;
    public bool leftJumped;
    public bool rightJumped;
    public bool leftServed;
    public bool rightServed;
    public bool leftFlatHit;
    public bool rightDropHit;
    public bool leftSkillUsed;
    public bool rightSkillUsed;
    public bool scoreAdvanced;
    public bool matchCompletedByScoring;
    public bool summaryReached;
    public bool profileSaveSuppressed;
    public bool profileFileUnchanged;
    public bool finiteState;
    public int finalLeftScore;
    public int finalRightScore;
    public int finalLeftGames;
    public int finalRightGames;
    public ScreenState finalScreen;
    public GameMode finalMode;
    public string profilePath = "";
    public string failure = "";

    public bool Passed
    {
        get
        {
            return modeCorrect
                && twoHumanPlayers
                && abilitiesEnabled
                && leftMoved
                && rightMoved
                && leftJumped
                && rightJumped
                && leftServed
                && rightServed
                && leftFlatHit
                && rightDropHit
                && leftSkillUsed
                && rightSkillUsed
                && scoreAdvanced
                && matchCompletedByScoring
                && summaryReached
                && profileSaveSuppressed
                && profileFileUnchanged
                && finiteState
                && string.IsNullOrEmpty(failure);
        }
    }

    public void FinalizeAssessment()
    {
        StringBuilder builder = new StringBuilder(failure ?? "");
        AppendFailure(builder, modeCorrect, "mode");
        AppendFailure(builder, twoHumanPlayers, "human-players");
        AppendFailure(builder, abilitiesEnabled, "abilities");
        AppendFailure(builder, leftMoved, "left-move");
        AppendFailure(builder, rightMoved, "right-move");
        AppendFailure(builder, leftJumped, "left-jump");
        AppendFailure(builder, rightJumped, "right-jump");
        AppendFailure(builder, leftServed, "left-serve");
        AppendFailure(builder, rightServed, "right-serve");
        AppendFailure(builder, leftFlatHit, "left-flat-hit");
        AppendFailure(builder, rightDropHit, "right-drop-hit");
        AppendFailure(builder, leftSkillUsed, "left-skill");
        AppendFailure(builder, rightSkillUsed, "right-skill");
        AppendFailure(builder, scoreAdvanced, "score");
        AppendFailure(builder, matchCompletedByScoring, "match-completion");
        AppendFailure(builder, summaryReached, "summary");
        AppendFailure(builder, profileSaveSuppressed, "save-suppression");
        AppendFailure(builder, profileFileUnchanged, "profile-file");
        AppendFailure(builder, finiteState, "finite-state");
        failure = builder.ToString();
    }

    private static void AppendFailure(StringBuilder builder, bool condition, string label)
    {
        if (condition)
        {
            return;
        }

        if (builder.Length > 0)
        {
            builder.Append(',');
        }

        builder.Append(label);
    }
}

public static class FireChampionLocalPvpFlowQa
{
    public const string ReportArgumentName = "-firechampion-qa-local-pvp-report";
    public const string QuitAfterReportArgumentName = "-firechampion-qa-exit-after-local-pvp";

    public static FireChampionLocalPvpFlowQaConfig FromCommandLine()
    {
        return Parse(Environment.GetCommandLineArgs());
    }

    public static FireChampionLocalPvpFlowQaConfig Parse(string[] args)
    {
        FireChampionLocalPvpFlowQaConfig config = new FireChampionLocalPvpFlowQaConfig();
        if (args == null)
        {
            return config;
        }

        for (int i = 0; i < args.Length; i++)
        {
            string raw = args[i] ?? "";
            string current = Normalize(raw);
            if (current == "firechampionqalocalpvpreport" || current == "firechampion-qa-local-pvp-report")
            {
                config.reportPath = i + 1 < args.Length ? NormalizePath(args[i + 1]) : "";
                continue;
            }

            const string reportPrefix = "firechampion-qa-local-pvp-report=";
            if (current.StartsWith(reportPrefix, StringComparison.Ordinal))
            {
                config.reportPath = NormalizePath(raw.Substring(raw.IndexOf('=') + 1));
                continue;
            }

            if (current == "firechampionqaexitafterlocalpvp" || current == "firechampion-qa-exit-after-local-pvp")
            {
                config.quitAfterReport = true;
            }
        }

        return config;
    }

    public static FireChampionFileFingerprint CaptureFile(string path)
    {
        FireChampionFileFingerprint fingerprint = new FireChampionFileFingerprint();
        if (string.IsNullOrEmpty(path) || !File.Exists(path))
        {
            return fingerprint;
        }

        FileInfo info = new FileInfo(path);
        fingerprint.exists = true;
        try
        {
            fingerprint.length = info.Length;
            fingerprint.lastWriteUtcTicks = info.LastWriteTimeUtc.Ticks;
            using (FileStream stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (SHA256 hash = SHA256.Create())
            {
                fingerprint.sha256 = BitConverter.ToString(hash.ComputeHash(stream)).Replace("-", "");
            }
            fingerprint.readable = true;
        }
        catch
        {
            fingerprint.readable = false;
            fingerprint.sha256 = "";
        }
        return fingerprint;
    }

    public static bool FileMatches(string path, FireChampionFileFingerprint expected)
    {
        FireChampionFileFingerprint current = CaptureFile(path);
        if (current.exists != expected.exists)
        {
            return false;
        }
        if (!expected.exists)
        {
            return true;
        }
        return current.readable
            && expected.readable
            && current.length == expected.length
            && current.lastWriteUtcTicks == expected.lastWriteUtcTicks
            && string.Equals(current.sha256 ?? "", expected.sha256 ?? "", StringComparison.Ordinal);
    }

    public static IEnumerator WriteReportAndMaybeQuit(FireChampionLocalPvpFlowQaConfig config, FireChampionLocalPvpFlowQaResult result)
    {
        if (config == null || !config.IsRequested)
        {
            yield break;
        }

        FireChampionLocalPvpFlowQaResult safe = result ?? new FireChampionLocalPvpFlowQaResult();
        safe.FinalizeAssessment();
        string failure;
        if (TryWriteReport(config.reportPath, safe, out failure))
        {
            Debug.Log("Fire Champion local PVP flow QA report written: " + config.reportPath);
        }
        else
        {
            Debug.LogError("Fire Champion local PVP flow QA report write failed: " + failure);
        }

        if (config.quitAfterReport)
        {
            yield return new WaitForSecondsRealtime(0.25f);
            Application.Quit();
        }
    }

    public static bool TryWriteReport(string path, FireChampionLocalPvpFlowQaResult result, out string failure)
    {
        try
        {
            string directory = Path.GetDirectoryName(path);
            if (!string.IsNullOrEmpty(directory))
            {
                Directory.CreateDirectory(directory);
            }

            File.WriteAllText(path, ReportText(result), Encoding.UTF8);
            failure = "";
            return true;
        }
        catch (Exception ex)
        {
            failure = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }

    public static string ReportText(FireChampionLocalPvpFlowQaResult result)
    {
        FireChampionLocalPvpFlowQaResult safe = result ?? new FireChampionLocalPvpFlowQaResult();
        StringBuilder builder = new StringBuilder();
        builder.AppendLine("Fire Champion Local PVP Flow QA");
        Append(builder, "passed", safe.Passed);
        Append(builder, "modeCorrect", safe.modeCorrect);
        Append(builder, "twoHumanPlayers", safe.twoHumanPlayers);
        Append(builder, "abilitiesEnabled", safe.abilitiesEnabled);
        Append(builder, "leftMoved", safe.leftMoved);
        Append(builder, "rightMoved", safe.rightMoved);
        Append(builder, "leftJumped", safe.leftJumped);
        Append(builder, "rightJumped", safe.rightJumped);
        Append(builder, "leftServed", safe.leftServed);
        Append(builder, "rightServed", safe.rightServed);
        Append(builder, "leftFlatHit", safe.leftFlatHit);
        Append(builder, "rightDropHit", safe.rightDropHit);
        Append(builder, "leftSkillUsed", safe.leftSkillUsed);
        Append(builder, "rightSkillUsed", safe.rightSkillUsed);
        Append(builder, "scoreAdvanced", safe.scoreAdvanced);
        Append(builder, "matchCompletedByScoring", safe.matchCompletedByScoring);
        Append(builder, "summaryReached", safe.summaryReached);
        Append(builder, "profileSaveSuppressed", safe.profileSaveSuppressed);
        Append(builder, "profileFileUnchanged", safe.profileFileUnchanged);
        Append(builder, "finiteState", safe.finiteState);
        Append(builder, "finalLeftScore", safe.finalLeftScore);
        Append(builder, "finalRightScore", safe.finalRightScore);
        Append(builder, "finalLeftGames", safe.finalLeftGames);
        Append(builder, "finalRightGames", safe.finalRightGames);
        builder.AppendLine("finalScreen=" + safe.finalScreen);
        builder.AppendLine("finalMode=" + safe.finalMode);
        builder.AppendLine("profilePath=" + safe.profilePath);
        builder.AppendLine("failure=" + safe.failure);
        builder.AppendLine("utc=" + DateTime.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        return builder.ToString();
    }

    private static string Normalize(string value)
    {
        return (value ?? "").Trim().TrimStart('-').ToLowerInvariant();
    }

    private static string NormalizePath(string path)
    {
        string trimmed = (path ?? "").Trim().Trim('"');
        return string.IsNullOrEmpty(trimmed) ? "" : Path.GetFullPath(trimmed);
    }

    private static void Append(StringBuilder builder, string key, bool value)
    {
        builder.AppendLine(key + "=" + (value ? "true" : "false"));
    }

    private static void Append(StringBuilder builder, string key, int value)
    {
        builder.AppendLine(key + "=" + value.ToString(CultureInfo.InvariantCulture));
    }
}
