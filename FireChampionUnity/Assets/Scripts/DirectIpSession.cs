using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading;

public sealed class DirectIpSession
{
    private sealed class SessionState
    {
        public readonly int id;
        public readonly bool isHost;
        public readonly object sendSync = new object();
        public TcpListener listener;
        public TcpClient client;
        public StreamReader reader;
        public StreamWriter writer;
        public Thread thread;
        public bool running = true;
        public bool connected;
        public bool terminal;
        public bool autoPongForQa = true;
        public int nextPingId = 1;
        public int pendingPingId;
        public long pendingPingTicks;
        public DateTime nextPingUtc;
        public DateTime connectedUtc;
        public DateTime lastValidReceiveUtc;

        public SessionState(int id, bool isHost)
        {
            this.id = id;
            this.isHost = isHost;
        }
    }

    private readonly object sync = new object();
    private readonly NetworkDiagnostics diagnostics = new NetworkDiagnostics();
    private readonly TimeSpan pingInterval;
    private readonly TimeSpan pingRetryInterval;
    private readonly TimeSpan disconnectTimeout;
    private SessionState currentSession;
    private int nextSessionId = 1;
    private string latestSnapshot = "";
    private string status = "未连接";
    private GameInput remoteInput;
    private DirectIpConnectionPhase phase = DirectIpConnectionPhase.Idle;

    public DirectIpSession()
        : this(1.0f, 2.5f, 6.0f)
    {
    }

    public DirectIpSession(float pingIntervalSeconds, float pingRetrySeconds)
        : this(pingIntervalSeconds, pingRetrySeconds, 6.0f)
    {
    }

    public DirectIpSession(float pingIntervalSeconds, float pingRetrySeconds, float disconnectTimeoutSeconds)
    {
        float normalizedInterval = Math.Max(0.1f, pingIntervalSeconds);
        float normalizedRetry = Math.Max(normalizedInterval + 0.1f, pingRetrySeconds);
        float normalizedTimeout = Math.Max(normalizedRetry + 0.1f, disconnectTimeoutSeconds);
        pingInterval = TimeSpan.FromSeconds(normalizedInterval);
        pingRetryInterval = TimeSpan.FromSeconds(normalizedRetry);
        disconnectTimeout = TimeSpan.FromSeconds(normalizedTimeout);
    }

    public NetworkDiagnostics Diagnostics
    {
        get { return diagnostics; }
    }

    public string Status
    {
        get
        {
            lock (sync)
            {
                return status;
            }
        }
    }

    public DirectIpConnectionPhase Phase
    {
        get
        {
            lock (sync)
            {
                return phase;
            }
        }
    }

    public GameInput RemoteInput
    {
        get
        {
            lock (sync)
            {
                return remoteInput;
            }
        }
    }

    public bool IsConnected
    {
        get
        {
            lock (sync)
            {
                return currentSession != null && currentSession.connected;
            }
        }
    }

    public void Host(int port)
    {
        Host(IPAddress.Any, port, "0.0.0.0");
    }

    public void HostLoopbackForQa(int port)
    {
        Host(IPAddress.Loopback, port, "127.0.0.1");
    }

    private void Host(IPAddress bindAddress, int port, string statusAddress)
    {
        SessionState session = BeginSession("等待连接 " + statusAddress + ":" + port, true);
        StartWorker(session, delegate { RunHost(session, bindAddress, port); });
    }

    public void Join(string ip, int port)
    {
        SessionState session = BeginSession("连接中 " + ip + ":" + port, false);
        StartWorker(session, delegate { RunClient(session, ip, port); });
    }

    public void Stop()
    {
        SessionState previous;
        lock (sync)
        {
            previous = currentSession;
            currentSession = null;
            if (previous != null)
            {
                previous.terminal = true;
                previous.running = false;
                previous.connected = false;
            }

            latestSnapshot = "";
            remoteInput = new GameInput();
            status = "未连接";
            phase = DirectIpConnectionPhase.Idle;
            diagnostics.Reset();
        }

        CloseTransport(previous);
    }

    public void SeedConnectedDiagnosticsForQa(string qaStatus)
    {
        SessionState session = BeginSession(string.IsNullOrEmpty(qaStatus) ? "QA 已连接" : qaStatus, true);
        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session))
            {
                return;
            }

            DateTime now = DateTime.UtcNow;
            session.connected = true;
            session.connectedUtc = now;
            session.lastValidReceiveUtc = now;
            phase = DirectIpConnectionPhase.Connected;
            diagnostics.MarkConnected();
            diagnostics.MarkSent(NetworkPacketKind.Snapshot);
            diagnostics.MarkSent(NetworkPacketKind.Snapshot);
            diagnostics.MarkSent(NetworkPacketKind.Ping);
            diagnostics.MarkReceived(NetworkPacketKind.Input);
            diagnostics.MarkReceived(NetworkPacketKind.Pong);
            diagnostics.MarkRoundTrip(18.0);
        }
    }

    public void SendInput(GameInput input)
    {
        SendLine(GetConnectedSession(), "I|" + input.Encode(), NetworkPacketKind.Input, true);
    }

    public void SendSnapshot(GameSnapshot snapshot)
    {
        if (snapshot != null)
        {
            SendLine(GetConnectedSession(), "S|" + snapshot.Encode(), NetworkPacketKind.Snapshot, true);
        }
    }

    public void Tick()
    {
        SessionState session;
        int pingId = 0;
        long pingTicks = 0;
        bool timedOut = false;
        DateTime now = DateTime.UtcNow;
        lock (sync)
        {
            session = currentSession;
            if (session == null || !session.running || !session.connected)
            {
                return;
            }

            timedOut = FireChampionNetworkHealth.HasTimedOut(
                session.connectedUtc,
                session.lastValidReceiveUtc,
                now,
                disconnectTimeout);
            if (!timedOut)
            {
                if (session.nextPingUtc == DateTime.MinValue)
                {
                    session.nextPingUtc = now;
                }

                bool pendingExpired = session.pendingPingId != 0
                    && new DateTime(session.pendingPingTicks, DateTimeKind.Utc) + pingRetryInterval <= now;
                if (now >= session.nextPingUtc && (session.pendingPingId == 0 || pendingExpired))
                {
                    pingId = session.nextPingId++;
                    pingTicks = now.Ticks;
                    session.pendingPingId = pingId;
                    session.pendingPingTicks = pingTicks;
                    session.nextPingUtc = now + pingInterval;
                }
            }
        }

        if (timedOut)
        {
            TryEndSession(session, FireChampionNetworkHealth.TimeoutStatus(disconnectTimeout));
            return;
        }

        if (pingId != 0)
        {
            SendLine(session, "P|" + pingId + "|" + pingTicks, NetworkPacketKind.Ping, true);
        }
    }

    public bool TryGetSnapshot(out GameSnapshot snapshot)
    {
        snapshot = null;
        string packet;
        lock (sync)
        {
            packet = latestSnapshot;
            latestSnapshot = "";
        }

        return !string.IsNullOrEmpty(packet)
            && FireChampionNetworkProtocol.TryDecodeSnapshot(packet, out snapshot);
    }

    internal void SendRawLineForQa(string line)
    {
        SendLine(GetConnectedSession(), line ?? "", NetworkPacketKind.Input, false);
    }

    internal void SetAutoPongForQa(bool enabled)
    {
        lock (sync)
        {
            if (currentSession != null && currentSession.running)
            {
                currentSession.autoPongForQa = enabled;
            }
        }
    }

    private SessionState BeginSession(string initialStatus, bool isHost)
    {
        Stop();
        lock (sync)
        {
            SessionState session = new SessionState(nextSessionId++, isHost);
            currentSession = session;
            latestSnapshot = "";
            remoteInput = new GameInput();
            status = initialStatus;
            phase = DirectIpConnectionPhase.Waiting;
            diagnostics.Reset();
            return session;
        }
    }

    private void StartWorker(SessionState session, ThreadStart action)
    {
        Thread worker = new Thread(action);
        worker.IsBackground = true;
        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session) || !session.running)
            {
                return;
            }

            session.thread = worker;
        }

        worker.Start();
    }

    private void RunHost(SessionState session, IPAddress bindAddress, int port)
    {
        string finalStatus = "对端已断开，可返回菜单重连。";
        try
        {
            TcpListener nextListener = new TcpListener(bindAddress, port);
            nextListener.Start();
            if (!PublishListener(session, nextListener))
            {
                nextListener.Stop();
                return;
            }

            TcpClient acceptedClient = nextListener.AcceptTcpClient();
            if (!PublishClient(session, acceptedClient))
            {
                acceptedClient.Close();
                return;
            }

            AttachStreams(session);
            MarkConnected(session, "已连接客户端");
            ReadLoop(session);
        }
        catch (Exception e)
        {
            finalStatus = BuildFailureStatus(session, "主机错误", e);
        }
        finally
        {
            TryEndSession(session, finalStatus);
        }
    }

    private void RunClient(SessionState session, string ip, int port)
    {
        string finalStatus = "对端已断开，可返回菜单重连。";
        try
        {
            TcpClient nextClient = new TcpClient();
            if (!PublishClient(session, nextClient))
            {
                nextClient.Close();
                return;
            }

            nextClient.Connect(ip, port);
            AttachStreams(session);
            MarkConnected(session, "已连接主机");
            ReadLoop(session);
        }
        catch (Exception e)
        {
            finalStatus = BuildFailureStatus(session, "连接失败", e);
        }
        finally
        {
            TryEndSession(session, finalStatus);
        }
    }

    private bool PublishListener(SessionState session, TcpListener nextListener)
    {
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                return false;
            }

            session.listener = nextListener;
            return true;
        }
    }

    private bool PublishClient(SessionState session, TcpClient nextClient)
    {
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                return false;
            }

            session.client = nextClient;
            return true;
        }
    }

    private void AttachStreams(SessionState session)
    {
        TcpClient activeClient = session.client;
        int timeoutMs = Math.Max(250, Math.Min(30000, (int)Math.Ceiling(disconnectTimeout.TotalMilliseconds)));
        activeClient.NoDelay = true;
        activeClient.ReceiveTimeout = Math.Max(1000, Math.Min(30000, timeoutMs + 1000));
        activeClient.SendTimeout = timeoutMs;
        NetworkStream stream = activeClient.GetStream();
        StreamReader nextReader = new StreamReader(stream);
        StreamWriter nextWriter = new StreamWriter(stream) { AutoFlush = true };

        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                nextReader.Dispose();
                nextWriter.Dispose();
                throw new OperationCanceledException("Session stopped while attaching streams.");
            }

            session.reader = nextReader;
            session.writer = nextWriter;
        }
    }

    private void MarkConnected(SessionState session, string connectedStatus)
    {
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                return;
            }

            DateTime now = DateTime.UtcNow;
            session.connected = true;
            session.connectedUtc = now;
            session.lastValidReceiveUtc = now;
            phase = DirectIpConnectionPhase.Connected;
            status = connectedStatus;
            diagnostics.MarkConnected();
        }
    }

    private void ReadLoop(SessionState session)
    {
        while (IsCurrentAndRunning(session))
        {
            StreamReader activeReader = session.reader;
            if (activeReader == null)
            {
                return;
            }

            string line;
            FireChampionBoundedLineStatus readStatus = FireChampionBoundedLineReader.ReadLine(
                activeReader,
                FireChampionNetworkProtocol.MaximumPacketCharacters,
                out line);
            if (readStatus == FireChampionBoundedLineStatus.EndOfStream)
            {
                return;
            }

            if (readStatus == FireChampionBoundedLineStatus.TooLong)
            {
                MarkMalformed(session);
                return;
            }

            ProcessLine(session, line);
        }
    }

    private void ProcessLine(SessionState session, string line)
    {
        if (string.IsNullOrEmpty(line) || FireChampionNetworkProtocol.IsOversized(line))
        {
            MarkMalformed(session);
            return;
        }

        if (line.StartsWith("I|", StringComparison.Ordinal))
        {
            if (!session.isHost)
            {
                MarkMalformed(session);
                return;
            }

            GameInput input;
            if (!FireChampionNetworkProtocol.TryDecodeInput(line.Substring(2), out input))
            {
                MarkMalformed(session);
                return;
            }

            lock (sync)
            {
                if (!IsCurrentAndRunningWithoutLock(session)) return;
                remoteInput = input;
                MarkValidReceivedWithoutLock(session, NetworkPacketKind.Input);
            }
        }
        else if (line.StartsWith("S|", StringComparison.Ordinal))
        {
            if (session.isHost)
            {
                MarkMalformed(session);
                return;
            }

            string payload = line.Substring(2);
            GameSnapshot ignored;
            if (!FireChampionNetworkProtocol.TryDecodeSnapshot(payload, out ignored))
            {
                MarkMalformed(session);
                return;
            }

            lock (sync)
            {
                if (!IsCurrentAndRunningWithoutLock(session)) return;
                latestSnapshot = payload;
                MarkValidReceivedWithoutLock(session, NetworkPacketKind.Snapshot);
            }
        }
        else if (line.StartsWith("P|", StringComparison.Ordinal))
        {
            string payload = line.Substring(2);
            int pingId;
            long sentTicks;
            if (!FireChampionNetworkProtocol.TryDecodePing(payload, out pingId, out sentTicks))
            {
                MarkMalformed(session);
                return;
            }

            if (MarkReceived(session, NetworkPacketKind.Ping) && ShouldAutoPong(session))
            {
                SendLine(session, "O|" + pingId + "|" + sentTicks, NetworkPacketKind.Pong, true);
            }
        }
        else if (line.StartsWith("O|", StringComparison.Ordinal))
        {
            int pingId;
            long sentTicks;
            if (!FireChampionNetworkProtocol.TryDecodePing(line.Substring(2), out pingId, out sentTicks)
                || !TryAcceptPong(session, pingId, sentTicks))
            {
                MarkMalformed(session);
            }
        }
        else
        {
            MarkMalformed(session);
        }
    }

    private SessionState GetConnectedSession()
    {
        lock (sync)
        {
            return currentSession != null && currentSession.running && currentSession.connected
                ? currentSession
                : null;
        }
    }

    private void SendLine(SessionState session, string line, NetworkPacketKind kind, bool countDiagnostics)
    {
        if (session == null)
        {
            return;
        }

        try
        {
            lock (session.sendSync)
            {
                StreamWriter activeWriter;
                lock (sync)
                {
                    if (!IsCurrentAndRunningWithoutLock(session) || !session.connected)
                    {
                        return;
                    }

                    activeWriter = session.writer;
                }

                if (activeWriter == null)
                {
                    return;
                }

                activeWriter.WriteLine(line);
            }

            if (countDiagnostics)
            {
                lock (sync)
                {
                    if (IsCurrentAndRunningWithoutLock(session))
                    {
                        diagnostics.MarkSent(kind);
                    }
                }
            }
        }
        catch (Exception e)
        {
            TryEndSession(session, "发送失败，对端连接已中断：" + e.Message);
        }
    }

    private bool MarkReceived(SessionState session, NetworkPacketKind kind)
    {
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                return false;
            }

            MarkValidReceivedWithoutLock(session, kind);
            return true;
        }
    }

    private void MarkValidReceivedWithoutLock(SessionState session, NetworkPacketKind kind)
    {
        session.lastValidReceiveUtc = DateTime.UtcNow;
        diagnostics.MarkReceived(kind);
    }

    private void MarkMalformed(SessionState session)
    {
        lock (sync)
        {
            if (IsCurrentAndRunningWithoutLock(session))
            {
                diagnostics.MarkMalformed();
            }
        }
    }

    private bool ShouldAutoPong(SessionState session)
    {
        lock (sync)
        {
            return IsCurrentAndRunningWithoutLock(session) && session.autoPongForQa;
        }
    }

    private bool TryAcceptPong(SessionState session, int pingId, long sentTicks)
    {
        DateTime now = DateTime.UtcNow;
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session)
                || session.pendingPingId == 0
                || pingId != session.pendingPingId
                || sentTicks != session.pendingPingTicks)
            {
                return false;
            }

            session.pendingPingId = 0;
            session.pendingPingTicks = 0;
            MarkValidReceivedWithoutLock(session, NetworkPacketKind.Pong);
            double milliseconds = new TimeSpan(Math.Max(0, now.Ticks - sentTicks)).TotalMilliseconds;
            diagnostics.MarkRoundTrip(milliseconds);
            return true;
        }
    }

    private string BuildFailureStatus(SessionState session, string prefix, Exception exception)
    {
        lock (sync)
        {
            if (ReferenceEquals(currentSession, session) && session.connected)
            {
                return "连接中断：" + exception.Message;
            }
        }

        return prefix + "：" + exception.Message;
    }

    private bool TryEndSession(SessionState session, string finalStatus)
    {
        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session) || session.terminal)
            {
                return false;
            }

            session.terminal = true;
            session.running = false;
            session.connected = false;
            phase = DirectIpConnectionPhase.Disconnected;
            status = string.IsNullOrEmpty(finalStatus) ? "联机连接已中断。" : finalStatus;
        }

        CloseTransport(session);
        return true;
    }

    private bool IsCurrentAndRunning(SessionState session)
    {
        lock (sync)
        {
            return IsCurrentAndRunningWithoutLock(session);
        }
    }

    private bool IsCurrentAndRunningWithoutLock(SessionState session)
    {
        return ReferenceEquals(currentSession, session) && session.running && !session.terminal;
    }

    private static void CloseTransport(SessionState session)
    {
        if (session == null)
        {
            return;
        }

        try { if (session.client != null) session.client.Close(); } catch { }
        try { if (session.listener != null) session.listener.Stop(); } catch { }
    }
}
