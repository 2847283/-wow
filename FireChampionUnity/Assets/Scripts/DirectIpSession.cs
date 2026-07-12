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
        public readonly object sendSync = new object();
        public TcpListener listener;
        public TcpClient client;
        public StreamReader reader;
        public StreamWriter writer;
        public Thread thread;
        public bool running = true;
        public bool connected;
        public int nextPingId = 1;
        public int pendingPingId;
        public long pendingPingTicks;
        public DateTime nextPingUtc;

        public SessionState(int id)
        {
            this.id = id;
        }
    }

    private readonly object sync = new object();
    private readonly NetworkDiagnostics diagnostics = new NetworkDiagnostics();
    private readonly TimeSpan pingInterval;
    private readonly TimeSpan pingRetryInterval;
    private SessionState currentSession;
    private int nextSessionId = 1;
    private string latestSnapshot = "";
    private string status = "未连接";
    private GameInput remoteInput;

    public DirectIpSession()
        : this(1.0f, 2.5f)
    {
    }

    public DirectIpSession(float pingIntervalSeconds, float pingRetrySeconds)
    {
        float normalizedInterval = Math.Max(0.1f, pingIntervalSeconds);
        float normalizedRetry = Math.Max(normalizedInterval + 0.1f, pingRetrySeconds);
        pingInterval = TimeSpan.FromSeconds(normalizedInterval);
        pingRetryInterval = TimeSpan.FromSeconds(normalizedRetry);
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
        SessionState session = BeginSession("等待连接 " + statusAddress + ":" + port);
        StartWorker(session, delegate { RunHost(session, bindAddress, port); });
    }

    public void Join(string ip, int port)
    {
        SessionState session = BeginSession("连接中 " + ip + ":" + port);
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
                previous.running = false;
                previous.connected = false;
            }

            latestSnapshot = "";
            remoteInput = new GameInput();
            status = "未连接";
            diagnostics.Reset();
        }

        CloseTransport(previous);
    }

    public void SeedConnectedDiagnosticsForQa(string qaStatus)
    {
        SessionState session = BeginSession(string.IsNullOrEmpty(qaStatus) ? "QA 已连接" : qaStatus);
        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session))
            {
                return;
            }

            session.connected = true;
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
        SessionState session = GetConnectedSession();
        SendLine(session, "I|" + input.Encode(), NetworkPacketKind.Input);
    }

    public void SendSnapshot(GameSnapshot snapshot)
    {
        SessionState session = GetConnectedSession();
        SendLine(session, "S|" + snapshot.Encode(), NetworkPacketKind.Snapshot);
    }

    public void Tick()
    {
        SessionState session;
        int pingId;
        long pingTicks;
        DateTime now = DateTime.UtcNow;
        lock (sync)
        {
            session = currentSession;
            if (session == null || !session.running || !session.connected)
            {
                return;
            }

            if (session.nextPingUtc == DateTime.MinValue)
            {
                session.nextPingUtc = now;
            }

            bool pendingExpired = session.pendingPingId != 0
                && new DateTime(session.pendingPingTicks, DateTimeKind.Utc) + pingRetryInterval <= now;
            if (now < session.nextPingUtc || (session.pendingPingId != 0 && !pendingExpired))
            {
                return;
            }

            pingId = session.nextPingId++;
            pingTicks = now.Ticks;
            session.pendingPingId = pingId;
            session.pendingPingTicks = pingTicks;
            session.nextPingUtc = now + pingInterval;
        }

        SendLine(session, "P|" + pingId + "|" + pingTicks, NetworkPacketKind.Ping);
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

        return !string.IsNullOrEmpty(packet) && GameSnapshot.TryDecode(packet, out snapshot);
    }

    private SessionState BeginSession(string initialStatus)
    {
        Stop();
        lock (sync)
        {
            SessionState session = new SessionState(nextSessionId++);
            currentSession = session;
            latestSnapshot = "";
            remoteInput = new GameInput();
            status = initialStatus;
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
        string finalStatus = "连接断开，可返回菜单重连";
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
            MarkConnected(session, "已连接客机");
            ReadLoop(session);
        }
        catch (Exception e)
        {
            finalStatus = "主机错误: " + e.Message;
        }
        finally
        {
            FinishSession(session, finalStatus);
        }
    }

    private void RunClient(SessionState session, string ip, int port)
    {
        string finalStatus = "连接断开，可返回菜单重连";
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
            finalStatus = "连接失败: " + e.Message;
        }
        finally
        {
            FinishSession(session, finalStatus);
        }
    }

    private bool PublishListener(SessionState session, TcpListener nextListener)
    {
        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session) || !session.running)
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
            if (!ReferenceEquals(currentSession, session) || !session.running)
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
        activeClient.NoDelay = true;
        activeClient.ReceiveTimeout = 30000;
        activeClient.SendTimeout = 30000;
        NetworkStream stream = activeClient.GetStream();
        StreamReader nextReader = new StreamReader(stream);
        StreamWriter nextWriter = new StreamWriter(stream) { AutoFlush = true };

        lock (sync)
        {
            if (!ReferenceEquals(currentSession, session) || !session.running)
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
            if (!ReferenceEquals(currentSession, session) || !session.running)
            {
                return;
            }

            session.connected = true;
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

            string line = activeReader.ReadLine();
            if (line == null)
            {
                return;
            }

            ProcessLine(session, line);
        }
    }

    private void ProcessLine(SessionState session, string line)
    {
        if (line.StartsWith("I|", StringComparison.Ordinal))
        {
            lock (sync)
            {
                if (!IsCurrentAndRunningWithoutLock(session)) return;
                remoteInput = GameInput.Decode(line.Substring(2));
                diagnostics.MarkReceived(NetworkPacketKind.Input);
            }
        }
        else if (line.StartsWith("S|", StringComparison.Ordinal))
        {
            lock (sync)
            {
                if (!IsCurrentAndRunningWithoutLock(session)) return;
                latestSnapshot = line.Substring(2);
                diagnostics.MarkReceived(NetworkPacketKind.Snapshot);
            }
        }
        else if (line.StartsWith("P|", StringComparison.Ordinal))
        {
            if (MarkReceived(session, NetworkPacketKind.Ping))
            {
                SendPong(session, line.Substring(2));
            }
        }
        else if (line.StartsWith("O|", StringComparison.Ordinal))
        {
            if (MarkReceived(session, NetworkPacketKind.Pong))
            {
                MarkPong(session, line.Substring(2));
            }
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

    private void SendLine(SessionState session, string line, NetworkPacketKind kind)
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

            lock (sync)
            {
                if (IsCurrentAndRunningWithoutLock(session))
                {
                    diagnostics.MarkSent(kind);
                }
            }
        }
        catch (Exception e)
        {
            SetStatusIfCurrent(session, "发送失败: " + e.Message);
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

            diagnostics.MarkReceived(kind);
            return true;
        }
    }

    private void SendPong(SessionState session, string pingPayload)
    {
        if (!string.IsNullOrEmpty(pingPayload))
        {
            SendLine(session, "O|" + pingPayload, NetworkPacketKind.Pong);
        }
    }

    private void MarkPong(SessionState session, string payload)
    {
        string[] parts = payload.Split('|');
        int pingId;
        long sentTicks;
        if (parts.Length < 2
            || !int.TryParse(parts[0], out pingId)
            || !long.TryParse(parts[1], out sentTicks))
        {
            return;
        }

        DateTime now = DateTime.UtcNow;
        lock (sync)
        {
            if (!IsCurrentAndRunningWithoutLock(session))
            {
                return;
            }

            if (session.pendingPingId != 0 && pingId == session.pendingPingId)
            {
                session.pendingPingId = 0;
                session.pendingPingTicks = 0;
            }

            double milliseconds = new TimeSpan(Math.Max(0, now.Ticks - sentTicks)).TotalMilliseconds;
            diagnostics.MarkRoundTrip(milliseconds);
        }
    }

    private void SetStatusIfCurrent(SessionState session, string nextStatus)
    {
        lock (sync)
        {
            if (ReferenceEquals(currentSession, session))
            {
                status = nextStatus;
            }
        }
    }

    private void FinishSession(SessionState session, string finalStatus)
    {
        lock (sync)
        {
            session.running = false;
            session.connected = false;
            if (ReferenceEquals(currentSession, session))
            {
                status = finalStatus;
            }
        }

        CloseTransport(session);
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
        return ReferenceEquals(currentSession, session) && session.running;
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
