public struct FireChampionNetworkMatchTransition
{
    public bool hasSnapshot;
    public bool activeMatch;
    public bool terminalMatch;
    public bool shouldRecordCompletion;
    public bool localPlayerWon;
    public Side winner;
}

public sealed class FireChampionNetworkMatchSync
{
    private bool sawActiveMatch;
    private bool recordedTerminalMatch;

    public void Reset()
    {
        sawActiveMatch = false;
        recordedTerminalMatch = false;
    }

    public FireChampionNetworkMatchTransition Observe(GameSnapshot snapshot)
    {
        FireChampionNetworkMatchTransition transition = new FireChampionNetworkMatchTransition();
        if (snapshot == null)
        {
            return transition;
        }

        transition.hasSnapshot = true;
        if (!snapshot.matchOver)
        {
            sawActiveMatch = true;
            recordedTerminalMatch = false;
            transition.activeMatch = true;
            return transition;
        }

        transition.terminalMatch = true;
        transition.winner = snapshot.WinnerSide();
        transition.localPlayerWon = transition.winner == Side.Right;
        transition.shouldRecordCompletion = sawActiveMatch && !recordedTerminalMatch;
        if (transition.shouldRecordCompletion)
        {
            recordedTerminalMatch = true;
        }

        return transition;
    }

    public static string LocalSummaryTitle(bool localPlayerWon)
    {
        return localPlayerWon ? "胜利！" : "惜败";
    }
}
