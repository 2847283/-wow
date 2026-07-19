using System;
using System.Net;
using System.Net.Sockets;
using System.Threading;

public sealed class FireChampionNetworkLoopbackQaResult
{
    public bool passed;
    public string failure = "";
    public int port;
    public int secondPort;
    public int thirdPort;
    public double elapsedSeconds;
    public bool hostConnected;
    public bool clientConnected;
    public bool inputReachedHost;
    public bool snapshotReachedClient;
    public bool pingPongObserved;
    public bool malformedPacketsRejected;
    public bool remoteDisconnectDetected;
    public bool silenceTimeoutDetected;
    public bool recoveryAfterFailurePassed;
    public bool reconnectPassed;
    public int roundsCompleted;
    public int requiredBurstPackets;
    public int malformedPacketsObserved;
    public NetworkDiagnosticsSnapshot hostDiagnostics;
    public NetworkDiagnosticsSnapshot clientDiagnostics;

    public string BuildReport()
    {
        return "port=" + port
            + ", secondPort=" + secondPort
            + ", thirdPort=" + thirdPort
            + ", elapsedSeconds=" + Math.Round(elapsedSeconds, 3)
            + ", roundsCompleted=" + roundsCompleted
            + ", reconnectPassed=" + reconnectPassed
            + ", recoveryAfterFailurePassed=" + recoveryAfterFailurePassed
            + ", hostConnected=" + hostConnected
            + ", clientConnected=" + clientConnected
            + ", inputReachedHost=" + inputReachedHost
            + ", snapshotReachedClient=" + snapshotReachedClient
            + ", pingPongObserved=" + pingPongObserved
            + ", malformedPacketsRejected=" + malformedPacketsRejected
            + ", malformedPacketsObserved=" + malformedPacketsObserved
            + ", remoteDisconnectDetected=" + remoteDisconnectDetected
            + ", silenceTimeoutDetected=" + silenceTimeoutDetected
            + ", hostSentSnapshots=" + Count(hostDiagnostics, NetworkPacketKind.Snapshot, true)
            + ", hostReceivedInputs=" + Count(hostDiagnostics, NetworkPacketKind.Input, false)
            + ", clientSentInputs=" + Count(clientDiagnostics, NetworkPacketKind.Input, true)
            + ", clientReceivedSnapshots=" + Count(clientDiagnostics, NetworkPacketKind.Snapshot, false)
            + ", requiredBurstPackets=" + requiredBurstPackets
            + ", clientRttMs=" + RoundTrip(clientDiagnostics)
            + (string.IsNullOrEmpty(failure) ? "" : ", failure=" + failure);
    }

    private static int Count(NetworkDiagnosticsSnapshot diagnostics, NetworkPacketKind kind, bool sent)
    {
        if (diagnostics == null)
        {
            return 0;
        }

        if (kind == NetworkPacketKind.Input)
        {
            return sent ? diagnostics.sentInputs : diagnostics.receivedInputs;
        }

        if (kind == NetworkPacketKind.Snapshot)
        {
            return sent ? diagnostics.sentSnapshots : diagnostics.receivedSnapshots;
        }

        if (kind == NetworkPacketKind.Ping)
        {
            return sent ? diagnostics.sentPings : diagnostics.receivedPings;
        }

        return sent ? diagnostics.sentPongs : diagnostics.receivedPongs;
    }

    private static string RoundTrip(NetworkDiagnosticsSnapshot diagnostics)
    {
        if (diagnostics == null || diagnostics.lastRoundTripMs < 0.0)
        {
            return "--";
        }

        return Math.Round(diagnostics.lastRoundTripMs, 1).ToString("0.0");
    }
}

public static class FireChampionNetworkLoopbackQa
{
    private const int DefaultTimeoutMs = 3000;
    private const int RequiredRounds = 3;
    private const int RequiredBurstPackets = 8;

    private sealed class RoundResult
    {
        public bool passed;
        public string failure = "";
        public bool hostConnected;
        public bool clientConnected;
        public bool inputReachedHost;
        public bool snapshotReachedClient;
        public bool pingPongObserved;
        public bool malformedPacketsRejected;
        public NetworkDiagnosticsSnapshot hostDiagnostics;
        public NetworkDiagnosticsSnapshot clientDiagnostics;
    }

    public static FireChampionNetworkLoopbackQaResult Run()
    {
        return Run(DefaultTimeoutMs);
    }

    public static FireChampionNetworkLoopbackQaResult Run(int timeoutMs)
    {
        FireChampionNetworkLoopbackQaResult result = new FireChampionNetworkLoopbackQaResult();
        result.requiredBurstPackets = RequiredBurstPackets;

        DirectIpSession host = new DirectIpSession(0.05f, 0.15f, 0.45f);
        DirectIpSession client = new DirectIpSession(0.05f, 0.15f, 0.45f);
        DateTime started = DateTime.UtcNow;
        GameInput expectedInput = CreateExpectedInput();
        GameSnapshot expectedSnapshot = CreateExpectedSnapshot();

        try
        {
            bool everyRoundConnected = true;
            bool everyRoundInputPassed = true;
            bool everyRoundSnapshotPassed = true;
            bool everyRoundPingPassed = true;
            for (int round = 0; round < RequiredRounds; round++)
            {
                if (round > 0)
                {
                    host.Stop();
                    client.Stop();
                    Thread.Sleep(20);
                }

                int port = FindAvailableLoopbackPort();
                SetRoundPort(result, round, port);
                RoundResult roundResult = RunRound(
                    host,
                    client,
                    port,
                    timeoutMs,
                    expectedInput,
                    expectedSnapshot,
                    round == 0);

                result.hostDiagnostics = roundResult.hostDiagnostics;
                result.clientDiagnostics = roundResult.clientDiagnostics;
                everyRoundConnected &= roundResult.hostConnected && roundResult.clientConnected;
                everyRoundInputPassed &= roundResult.inputReachedHost;
                everyRoundSnapshotPassed &= roundResult.snapshotReachedClient;
                everyRoundPingPassed &= roundResult.pingPongObserved;

                if (!roundResult.passed)
                {
                    result.failure = "Round " + (round + 1) + " failed: " + roundResult.failure;
                    break;
                }

                if (round == 0)
                {
                    result.malformedPacketsRejected = roundResult.malformedPacketsRejected;
                    result.malformedPacketsObserved = MalformedCount(roundResult.hostDiagnostics)
                        + MalformedCount(roundResult.clientDiagnostics);
                    client.Stop();
                    result.remoteDisconnectDetected = WaitForDisconnected(host, timeoutMs, false);
                    if (!result.remoteDisconnectDetected)
                    {
                        result.failure = "Round 1 failed: host did not observe the remote close.";
                        break;
                    }
                }
                else if (round == 1)
                {
                    client.SetAutoPongForQa(false);
                    result.silenceTimeoutDetected = WaitForDisconnected(host, timeoutMs, true);
                    if (!result.silenceTimeoutDetected)
                    {
                        result.failure = "Round 2 failed: host did not enter the silence-timeout state.";
                        break;
                    }
                }
                else
                {
                    result.recoveryAfterFailurePassed = true;
                }

                result.roundsCompleted++;
            }

            result.hostConnected = everyRoundConnected;
            result.clientConnected = everyRoundConnected;
            result.inputReachedHost = everyRoundInputPassed;
            result.snapshotReachedClient = everyRoundSnapshotPassed;
            result.pingPongObserved = everyRoundPingPassed;
            result.reconnectPassed = result.roundsCompleted == RequiredRounds;
            result.passed = result.reconnectPassed
                && result.recoveryAfterFailurePassed
                && result.hostConnected
                && result.clientConnected
                && result.inputReachedHost
                && result.snapshotReachedClient
                && result.pingPongObserved
                && result.malformedPacketsRejected
                && result.remoteDisconnectDetected
                && result.silenceTimeoutDetected;
            result.elapsedSeconds = (DateTime.UtcNow - started).TotalSeconds;

            if (!result.passed && string.IsNullOrEmpty(result.failure))
            {
                result.failure = "Loopback resilience sequence did not complete all required rounds.";
            }
        }
        catch (Exception e)
        {
            result.elapsedSeconds = (DateTime.UtcNow - started).TotalSeconds;
            result.failure = e.GetType().Name + ": " + e.Message;
        }
        finally
        {
            result.hostDiagnostics = result.hostDiagnostics ?? host.Diagnostics.Capture();
            result.clientDiagnostics = result.clientDiagnostics ?? client.Diagnostics.Capture();
            host.Stop();
            client.Stop();
        }

        return result;
    }

    private static RoundResult RunRound(
        DirectIpSession host,
        DirectIpSession client,
        int port,
        int timeoutMs,
        GameInput expectedInput,
        GameSnapshot expectedSnapshot,
        bool injectMalformedPackets)
    {
        RoundResult result = new RoundResult();
        DateTime started = DateTime.UtcNow;
        DateTime lastPayloadSend = DateTime.MinValue;
        bool malformedPacketsSent = false;

        try
        {
            host.HostLoopbackForQa(port);
            Thread.Sleep(25);
            client.Join("127.0.0.1", port);

            while ((DateTime.UtcNow - started).TotalMilliseconds < timeoutMs)
            {
                host.Tick();
                client.Tick();

                if (host.IsConnected && client.IsConnected)
                {
                    if (injectMalformedPackets && !malformedPacketsSent)
                    {
                        SendMalformedPackets(host, client);
                        malformedPacketsSent = true;
                    }

                    if (ShouldSendPayload(lastPayloadSend))
                    {
                        client.SendInput(expectedInput);
                        host.SendSnapshot(expectedSnapshot);
                        lastPayloadSend = DateTime.UtcNow;
                    }
                }

                if (!result.inputReachedHost && InputMatches(host.RemoteInput, expectedInput))
                {
                    result.inputReachedHost = true;
                }

                GameSnapshot receivedSnapshot;
                if (client.TryGetSnapshot(out receivedSnapshot) && SnapshotMatches(receivedSnapshot, expectedSnapshot))
                {
                    result.snapshotReachedClient = true;
                }

                result.hostConnected = host.IsConnected;
                result.clientConnected = client.IsConnected;
                result.hostDiagnostics = host.Diagnostics.Capture();
                result.clientDiagnostics = client.Diagnostics.Capture();
                result.pingPongObserved = PingPongObserved(result.hostDiagnostics)
                    || PingPongObserved(result.clientDiagnostics);
                result.malformedPacketsRejected = !injectMalformedPackets
                    || (MalformedCount(result.hostDiagnostics) >= 4
                        && MalformedCount(result.clientDiagnostics) >= 2);

                bool burstCompleted = result.hostDiagnostics.receivedInputs >= RequiredBurstPackets
                    && result.clientDiagnostics.receivedSnapshots >= RequiredBurstPackets;
                if (result.hostConnected
                    && result.clientConnected
                    && result.inputReachedHost
                    && result.snapshotReachedClient
                    && result.pingPongObserved
                    && result.malformedPacketsRejected
                    && burstCompleted)
                {
                    result.passed = true;
                    return result;
                }

                Thread.Sleep(5);
            }

            result.failure = "Did not exchange the required valid, malformed, and ping/pong traffic before timeout.";
        }
        catch (Exception e)
        {
            result.failure = e.GetType().Name + ": " + e.Message;
        }

        result.hostDiagnostics = result.hostDiagnostics ?? host.Diagnostics.Capture();
        result.clientDiagnostics = result.clientDiagnostics ?? client.Diagnostics.Capture();
        return result;
    }

    private static void SendMalformedPackets(DirectIpSession host, DirectIpSession client)
    {
        client.SendRawLineForQa("I|2,0,0,0,0,0");
        client.SendRawLineForQa("P|bad|0");
        client.SendRawLineForQa("X|unknown");
        client.SendRawLineForQa("S|" + CreateExpectedSnapshot().Encode());
        host.SendRawLineForQa("S|not-a-snapshot");
        host.SendRawLineForQa("I|" + CreateExpectedInput().Encode());
    }

    private static bool WaitForDisconnected(DirectIpSession host, int timeoutMs, bool requireTimeoutStatus)
    {
        DateTime started = DateTime.UtcNow;
        while ((DateTime.UtcNow - started).TotalMilliseconds < timeoutMs)
        {
            host.Tick();
            if (!host.IsConnected && host.Phase == DirectIpConnectionPhase.Disconnected)
            {
                return !requireTimeoutStatus
                    || host.Status.IndexOf("超时", StringComparison.Ordinal) >= 0;
            }

            Thread.Sleep(5);
        }

        return false;
    }

    private static void SetRoundPort(FireChampionNetworkLoopbackQaResult result, int round, int port)
    {
        if (round == 0) result.port = port;
        else if (round == 1) result.secondPort = port;
        else result.thirdPort = port;
    }

    private static int MalformedCount(NetworkDiagnosticsSnapshot diagnostics)
    {
        return diagnostics == null ? 0 : diagnostics.malformedPackets;
    }

    private static bool ShouldSendPayload(DateTime lastSendUtc)
    {
        return lastSendUtc == DateTime.MinValue || (DateTime.UtcNow - lastSendUtc).TotalMilliseconds >= 15.0;
    }

    private static int FindAvailableLoopbackPort()
    {
        TcpListener listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        try
        {
            return ((IPEndPoint)listener.LocalEndpoint).Port;
        }
        finally
        {
            listener.Stop();
        }
    }

    private static GameInput CreateExpectedInput()
    {
        return new GameInput
        {
            horizontal = 1,
            vertical = -1,
            jumpPressed = true,
            swingPressed = true,
            skillPressed = true,
            skillHeld = false,
            dropIntent = true
        };
    }

    private static GameSnapshot CreateExpectedSnapshot()
    {
        return new GameSnapshot
        {
            leftX = -3.5f,
            leftY = 1.25f,
            leftFacing = 1,
            rightX = 4.25f,
            rightY = 0.75f,
            rightFacing = -1,
            ballX = 0.5f,
            ballY = 3.25f,
            ballVx = 6.75f,
            ballVy = -2.5f,
            ballSpin = 1.75f,
            leftScore = 2,
            rightScore = 1,
            leftEnergy = 42.0f,
            rightEnergy = 37.5f,
            waitingServe = false,
            server = 1,
            leftGames = 0,
            rightGames = 1,
            matchOver = false,
            summaryTitle = "Loopback|QA",
            summaryDetails = "Snapshot line A\nSnapshot line B",
            leftCharacter = 0,
            rightCharacter = 3,
            selectedCourt = 2,
            leftCosmetic = 1,
            rightCosmetic = 2,
            abilitiesEnabled = true,
            courtModifiersEnabled = true,
            pointsToWin = 7,
            winBy = 2,
            hardCap = 11,
            bestOf = 1,
            outOfBounds = true,
            matchWinner = -1,
            rallyHits = 7,
            longestRally = 11,
            smashes = 3,
            smashWinners = 2,
            errors = 4,
            skillsUsed = 5,
            serveFaults = 1,
            leftVy = 4.25f,
            leftGrounded = false,
            leftSwingTimer = 0.18f,
            leftVisualMoveDirection = 1,
            rightVy = -2.5f,
            rightGrounded = false,
            rightSwingTimer = 0.07f,
            rightVisualMoveDirection = -1
        };
    }

    private static bool InputMatches(GameInput actual, GameInput expected)
    {
        return actual.horizontal == expected.horizontal
            && actual.vertical == expected.vertical
            && actual.jumpPressed == expected.jumpPressed
            && actual.swingPressed == expected.swingPressed
            && actual.skillPressed == expected.skillPressed
            && actual.skillHeld == expected.skillHeld
            && actual.dropIntent == expected.dropIntent;
    }

    private static bool SnapshotMatches(GameSnapshot actual, GameSnapshot expected)
    {
        return Nearly(actual.leftX, expected.leftX)
            && Nearly(actual.leftY, expected.leftY)
            && actual.leftFacing == expected.leftFacing
            && Nearly(actual.rightX, expected.rightX)
            && Nearly(actual.rightY, expected.rightY)
            && actual.rightFacing == expected.rightFacing
            && Nearly(actual.ballX, expected.ballX)
            && Nearly(actual.ballY, expected.ballY)
            && Nearly(actual.ballVx, expected.ballVx)
            && Nearly(actual.ballVy, expected.ballVy)
            && Nearly(actual.ballSpin, expected.ballSpin)
            && actual.leftScore == expected.leftScore
            && actual.rightScore == expected.rightScore
            && Nearly(actual.leftEnergy, expected.leftEnergy)
            && Nearly(actual.rightEnergy, expected.rightEnergy)
            && actual.waitingServe == expected.waitingServe
            && actual.server == expected.server
            && actual.leftGames == expected.leftGames
            && actual.rightGames == expected.rightGames
            && actual.matchOver == expected.matchOver
            && actual.summaryTitle == expected.summaryTitle
            && actual.summaryDetails == expected.summaryDetails
            && actual.hasMetadata
            && actual.leftCharacter == expected.leftCharacter
            && actual.rightCharacter == expected.rightCharacter
            && actual.selectedCourt == expected.selectedCourt
            && actual.leftCosmetic == expected.leftCosmetic
            && actual.rightCosmetic == expected.rightCosmetic
            && actual.abilitiesEnabled == expected.abilitiesEnabled
            && actual.courtModifiersEnabled == expected.courtModifiersEnabled
            && actual.pointsToWin == expected.pointsToWin
            && actual.winBy == expected.winBy
            && actual.hardCap == expected.hardCap
            && actual.bestOf == expected.bestOf
            && actual.outOfBounds == expected.outOfBounds
            && actual.hasMatchState
            && actual.matchWinner == expected.matchWinner
            && actual.rallyHits == expected.rallyHits
            && actual.longestRally == expected.longestRally
            && actual.smashes == expected.smashes
            && actual.smashWinners == expected.smashWinners
            && actual.errors == expected.errors
            && actual.skillsUsed == expected.skillsUsed
            && actual.serveFaults == expected.serveFaults
            && actual.hasAnimationState
            && Nearly(actual.leftVy, expected.leftVy)
            && actual.leftGrounded == expected.leftGrounded
            && Nearly(actual.leftSwingTimer, expected.leftSwingTimer)
            && actual.leftVisualMoveDirection == expected.leftVisualMoveDirection
            && Nearly(actual.rightVy, expected.rightVy)
            && actual.rightGrounded == expected.rightGrounded
            && Nearly(actual.rightSwingTimer, expected.rightSwingTimer)
            && actual.rightVisualMoveDirection == expected.rightVisualMoveDirection;
    }

    private static bool PingPongObserved(NetworkDiagnosticsSnapshot diagnostics)
    {
        return diagnostics != null
            && diagnostics.sentPings > 0
            && diagnostics.receivedPongs > 0
            && diagnostics.lastRoundTripMs >= 0.0;
    }

    private static bool Nearly(float a, float b)
    {
        return Math.Abs(a - b) <= 0.001f;
    }
}
