using System;
using System.IO;
using System.Text;

public static class FireChampionAtomicFileStore
{
    public const string BackupSuffix = ".bak";
    public const string TemporarySuffix = ".tmp";

    private static readonly Encoding Utf8NoBom = new UTF8Encoding(false);

    public static bool WriteTextWithBackup(string path, string contents, out string failure)
    {
        failure = "";
        if (string.IsNullOrWhiteSpace(path))
        {
            failure = "目标路径为空";
            return false;
        }

        if (contents == null)
        {
            failure = "写入内容为空";
            return false;
        }

        string fullPath = Path.GetFullPath(path);
        string directory = Path.GetDirectoryName(fullPath);
        string temporaryPath = fullPath + TemporarySuffix;
        string backupPath = fullPath + BackupSuffix;

        try
        {
            if (!string.IsNullOrEmpty(directory))
            {
                Directory.CreateDirectory(directory);
            }

            DeleteIfExists(temporaryPath);
            WriteDurableText(temporaryPath, contents);

            if (File.Exists(fullPath))
            {
                ReplaceWithBackup(temporaryPath, fullPath, backupPath);
            }
            else
            {
                File.Move(temporaryPath, fullPath);
                File.Copy(fullPath, backupPath, true);
            }

            DeleteIfExists(temporaryPath);
            return true;
        }
        catch (Exception ex)
        {
            failure = ex.Message;
            TryDelete(temporaryPath);
            return false;
        }
    }

    public static bool TryReadValidatedText(
        string path,
        Func<string, bool> validator,
        out string contents,
        out bool recoveredFromBackup,
        out bool primaryRepairSucceeded,
        out string failure)
    {
        contents = "";
        recoveredFromBackup = false;
        primaryRepairSucceeded = true;
        failure = "";

        if (string.IsNullOrWhiteSpace(path) || validator == null)
        {
            failure = "读取路径或验证器无效";
            return false;
        }

        string fullPath = Path.GetFullPath(path);
        string backupPath = fullPath + BackupSuffix;
        string primaryFailure;
        if (TryReadValid(fullPath, validator, out contents, out primaryFailure))
        {
            return true;
        }

        string backupFailure;
        if (!TryReadValid(backupPath, validator, out contents, out backupFailure))
        {
            primaryRepairSucceeded = false;
            failure = "主档案无效: " + primaryFailure + "; 备份无效: " + backupFailure;
            return false;
        }

        recoveredFromBackup = true;
        string repairFailure;
        primaryRepairSucceeded = RestorePrimary(fullPath, contents, out repairFailure);
        if (!primaryRepairSucceeded)
        {
            failure = "已读取备份，但主档案修复失败: " + repairFailure;
        }

        return true;
    }

    private static bool TryReadValid(string path, Func<string, bool> validator, out string contents, out string failure)
    {
        contents = "";
        failure = "";
        if (!File.Exists(path))
        {
            failure = "文件不存在";
            return false;
        }

        try
        {
            contents = File.ReadAllText(path, Encoding.UTF8);
            if (!validator(contents))
            {
                failure = "内容验证失败";
                contents = "";
                return false;
            }

            return true;
        }
        catch (Exception ex)
        {
            failure = ex.Message;
            contents = "";
            return false;
        }
    }

    private static bool RestorePrimary(string path, string contents, out string failure)
    {
        failure = "";
        string temporaryPath = path + TemporarySuffix;
        try
        {
            DeleteIfExists(temporaryPath);
            WriteDurableText(temporaryPath, contents);
            DeleteIfExists(path);
            File.Move(temporaryPath, path);
            return true;
        }
        catch (Exception ex)
        {
            failure = ex.Message;
            TryDelete(temporaryPath);
            return false;
        }
    }

    private static void ReplaceWithBackup(string temporaryPath, string path, string backupPath)
    {
        try
        {
            File.Replace(temporaryPath, path, backupPath, true);
        }
        catch (PlatformNotSupportedException)
        {
            ReplaceWithPortableFallback(temporaryPath, path, backupPath);
        }
        catch (IOException)
        {
            ReplaceWithPortableFallback(temporaryPath, path, backupPath);
        }
    }

    private static void ReplaceWithPortableFallback(string temporaryPath, string path, string backupPath)
    {
        File.Copy(path, backupPath, true);
        File.Delete(path);
        File.Move(temporaryPath, path);
    }

    private static void WriteDurableText(string path, string contents)
    {
        byte[] bytes = Utf8NoBom.GetBytes(contents);
        using (FileStream stream = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None))
        {
            stream.Write(bytes, 0, bytes.Length);
            stream.Flush(true);
        }
    }

    private static void DeleteIfExists(string path)
    {
        if (File.Exists(path))
        {
            File.Delete(path);
        }
    }

    private static void TryDelete(string path)
    {
        try
        {
            DeleteIfExists(path);
        }
        catch
        {
            // A later write retries cleanup; the caller still receives the original failure.
        }
    }
}
