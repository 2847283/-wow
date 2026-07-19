# Network Resilience And Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Detect silent or closed direct-IP peers promptly, reject malformed packets without corrupting state, show a clear recovery prompt, and prove that a new session can reconnect after both failure types.

**Architecture:** Keep socket ownership in `DirectIpSession`, but move timeout decisions and packet validation into small pure helpers. Treat connection phase as explicit state, expose it to the waiting overlay, and extend the existing real-socket loopback QA instead of creating a parallel test harness.

**Tech Stack:** Unity 6000.4, C#, `TcpListener`/`TcpClient`, IMGUI, Unity editor validator, Windows x64 Player build.

---

### Task 1: Add pure network health and protocol helpers

**Files:**
- Create: `Assets/Scripts/FireChampionNetworkHealth.cs`
- Create: `Assets/Scripts/FireChampionNetworkProtocol.cs`
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add validator assertions for timeout anchors and malformed packets**

```csharp
Require(errors, FireChampionNetworkHealth.HasTimedOut(connected, DateTime.MinValue, connected.AddSeconds(7), TimeSpan.FromSeconds(6)), "Network health timeout check failed.");
Require(errors, !FireChampionNetworkProtocol.TryDecodeInput("bad", out ignoredInput), "Malformed input should be rejected.");
Require(errors, !FireChampionNetworkProtocol.TryDecodeSnapshot("bad", out ignoredSnapshot), "Malformed snapshot should be rejected.");
```

- [x] **Step 2: Implement the pure timeout policy**

```csharp
public static bool HasTimedOut(DateTime connectedUtc, DateTime lastReceivedUtc, DateTime nowUtc, TimeSpan timeout)
{
    DateTime anchor = lastReceivedUtc == DateTime.MinValue ? connectedUtc : lastReceivedUtc;
    return anchor != DateTime.MinValue && timeout > TimeSpan.Zero && nowUtc - anchor >= timeout;
}
```

- [x] **Step 3: Implement strict packet decoding**

```csharp
public static bool TryDecodeInput(string payload, out GameInput input);
public static bool TryDecodeSnapshot(string payload, out GameSnapshot snapshot);
public static bool TryDecodePing(string payload, out int pingId, out long sentTicks);
```

Inputs must have six or seven fields, movement axes must stay in `[-1, 1]`, booleans must be `0` or `1`, and ping IDs/ticks must be positive. `GameInput.Decode` remains backward compatible by delegating to `TryDecode` and returning a default value on failure.

### Task 2: Make session failure terminal and configurable

**Files:**
- Modify: `Assets/Scripts/DirectIpSession.cs`
- Modify: `Assets/Scripts/NetworkDiagnostics.cs`
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`
- Modify: `Assets/Scripts/FireChampionGame.cs`

- [x] **Step 1: Add explicit connection phases**

```csharp
public enum DirectIpConnectionPhase { Idle, Waiting, Connected, Disconnected }
public DirectIpConnectionPhase Phase { get; }
```

`BeginSession`, `MarkConnected`, terminal failure, and `Stop` must be the only phase transition points.

- [x] **Step 2: Add a data-driven silence timeout**

```csharp
public float disconnectTimeoutSeconds = 6.0f;
network = new DirectIpSession(balance.network.pingIntervalSeconds, balance.network.pingRetrySeconds, balance.network.disconnectTimeoutSeconds);
```

Normalization and validator rules require the timeout to exceed `pingRetrySeconds`.

- [x] **Step 3: End the session on timeout or send failure**

`Tick` checks the last valid receive time against the timeout. A terminal transition clears the connected flag once, preserves the first failure reason, closes the transport, and cannot be overwritten by the worker thread finishing later.

- [x] **Step 4: Count and ignore malformed packets**

Only strictly decoded input, snapshot, ping, and pong packets refresh liveness. Invalid or oversized lines increment `malformedPackets`, do not update gameplay state, and do not keep a silent connection alive.

### Task 3: Show recovery state in the playing overlay

**Files:**
- Modify: `Assets/Scripts/FireChampionOverlayRenderer.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Make overlay text phase-aware**

```csharp
public static string NetworkWaitingTitle(DirectIpConnectionPhase phase)
{
    return phase == DirectIpConnectionPhase.Disconnected ? "联机连接已中断" : "等待联机连接";
}
```

- [x] **Step 2: Keep the existing safe exit action**

The same button stops the session and returns to the network menu; disconnected state uses the clearer label `返回联机菜单并重连`.

### Task 4: Prove malformed-packet, disconnect, timeout, and reconnect behavior

**Files:**
- Modify: `Assets/Scripts/FireChampionNetworkLoopbackQa.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Extend the real-socket sequence to three rounds**

Round one exchanges burst traffic plus malformed lines, then stops the client and requires the host to observe remote closure. Round two exchanges normal traffic, suppresses QA Pong replies, and requires the host silence timeout. Round three reconnects both reused session objects and completes normal burst traffic.

- [x] **Step 2: Add explicit report fields**

```csharp
public bool malformedPacketsRejected;
public bool remoteDisconnectDetected;
public bool silenceTimeoutDetected;
public bool recoveryAfterFailurePassed;
```

- [x] **Step 3: Require every resilience gate in the editor validator**

The validator must fail unless all three rounds complete, valid gameplay traffic survives malformed lines, disconnect and timeout states are observed, and the final reconnect succeeds.

### Task 5: Build, run, inspect, and package

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `outputs/LATEST_BUILD.txt`

- [x] **Step 1: Run Unity project validation**

Run `FireChampionProjectValidator.ValidateOrThrow`; expect network health/protocol checks, the three-round loopback report, AI simulation, persistence QA, and overall validation to pass.

- [x] **Step 2: Build the Windows x64 Player**

Run `BuildFireChampion.BuildWindowsExe`; expect `Build Finished, Result: Success` and `Fire Champion Windows build result: Succeeded`.

- [x] **Step 3: Run Player stability and visible network-waiting QA**

Run the 60-second auto-match stability report and capture a 1280x720 network-waiting view. Inspect for a readable status panel, no overlap, no process leak, and no Player log errors.

- [x] **Step 4: Update evidence and packages**

Document that local disconnect/timeout recovery is covered while two-machine firewall/router/jitter acceptance remains open. Rebuild dated Windows and Unity-project zips under `F:\东西\智能体\项目\ai小玩意\outputs` and record hashes in `LATEST_BUILD.txt`.
