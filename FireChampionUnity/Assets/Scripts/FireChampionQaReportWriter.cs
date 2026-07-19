using System;
using System.IO;
using System.Text;
using UnityEngine;

public static class FireChampionQaReportWriter
{
    public static bool TryWriteAllText(string reportType, string reportPath, string contents)
    {
        string failure;
        if (TryWriteAllText(reportPath, contents, out failure))
        {
            return true;
        }

        string safeType = string.IsNullOrWhiteSpace(reportType) ? "unknown" : reportType;
        Debug.LogError("Fire Champion QA report write failed (" + safeType + "): " + reportPath + "\n" + failure);
        return false;
    }

    public static bool TryWriteAllText(string reportPath, string contents, out string failure)
    {
        failure = "";
        try
        {
            if (string.IsNullOrWhiteSpace(reportPath))
            {
                throw new ArgumentException("Report path is empty.", nameof(reportPath));
            }

            string directory = Path.GetDirectoryName(reportPath);
            if (!string.IsNullOrEmpty(directory))
            {
                Directory.CreateDirectory(directory);
            }

            File.WriteAllText(reportPath, contents ?? "", Encoding.UTF8);
            return true;
        }
        catch (Exception ex)
        {
            failure = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }
}
