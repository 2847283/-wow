public static class FireChampionProfileSaveFeedback
{
    private const string DefaultSuccessMessage = "档案已保存";
    private const string DefaultFailureMessage = "档案保存失败，请检查保存目录或磁盘状态";

    public static string Message(bool succeeded, string successMessage, string storeStatus)
    {
        if (succeeded)
        {
            return string.IsNullOrWhiteSpace(successMessage)
                ? DefaultSuccessMessage
                : successMessage.Trim();
        }

        return string.IsNullOrWhiteSpace(storeStatus)
            ? DefaultFailureMessage
            : storeStatus.Trim();
    }
}
