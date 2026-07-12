# Direct-IP Session Hardening Implementation Plan

> **For Codex:** Execute this plan in order and keep the Unity validator green after each behavioral change.

**Goal:** Make direct-IP hosting, joining, stopping, and reconnecting deterministic under overlapping network-thread shutdown and concurrent ping/gameplay sends.

**Architecture:** Replace the shared socket/thread fields in `DirectIpSession` with one session-scoped state object per connection attempt. Each worker captures its own state, may publish results only while it is current, and serializes writes through a session-local lock. Extend loopback QA to exercise two consecutive sessions with burst traffic so stale workers and packet interleaving become observable failures.

**Tech Stack:** Unity 6000.4, C#, `TcpListener`/`TcpClient`, existing editor validator and Windows Player QA flow.

---

### Task 1: Isolate connection lifetime

**Files:**
- Modify: `Assets/Scripts/DirectIpSession.cs`

1. Add a private session state that owns listener, client, reader, writer, thread, connection flags, ping state, and a send lock.
2. Make `Host`, `Join`, and QA seeding publish a fresh current session after stopping the previous one.
3. Make worker threads use only their captured session and guard all externally visible status/input/snapshot/diagnostic updates with a current-session check.
4. Make `Stop` detach the current session before closing its socket/listener, so a stale worker cannot affect a later connection.

### Task 2: Serialize packet writes

**Files:**
- Modify: `Assets/Scripts/DirectIpSession.cs`

1. Route input, snapshot, ping, and pong through `SendLine(SessionState, ...)`.
2. Hold the session-local send lock for each complete line write.
3. Record diagnostics only for the current session and surface send failures without overwriting a replacement session's status.

### Task 3: Prove reconnect and burst behavior

**Files:**
- Modify: `Assets/Scripts/FireChampionNetworkLoopbackQa.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

1. Run two complete host/client loopback rounds on fresh ports using the same `DirectIpSession` instances.
2. Send repeated input and snapshot packets while both sides also issue ping/pong traffic.
3. Require both rounds to connect, exchange multiple gameplay packets, observe ping/pong, and stop cleanly.
4. Include per-round packet counts and reconnect status in the validator report.

### Task 4: Verify and document

**Files:**
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `outputs/LATEST_BUILD.txt` after a successful build

1. Run `FireChampionProjectValidator.ValidateOrThrow` in Unity batch mode.
2. Build the Windows x64 Player with `BuildFireChampion.BuildWindowsExe`.
3. Run Player auto-match stability and representative screenshot QA.
4. Update the gap audit with the exact evidence and retain two-machine LAN/public-network testing as an explicit remaining risk.
5. Refresh dated Windows and Unity-project packages under the existing F-drive `outputs` directory.
